"""Build a local visual index and tentative observations from Star Rail footage.

Use an ordinary local video file or stills named m-ss[.sss].jpg or seconds.png.
Times use seconds or m:ss. The end time is exclusive. No external services.
"""
import argparse
import csv
import math
import re
import time
from pathlib import Path

import cv2
import numpy as np

from damage_digits import read_counter
from render_log import FIELDS, seconds

EVIDENCE = "time frame clock counter read distance change cue caption overview cell hud row".split()
STILLS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
MOVIES = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".ts", ".mpg", ".mpeg"}


def timestamp(value):
    t = seconds(value) if ":" in value else float(value)
    if not math.isfinite(t) or t < 0:
        raise ValueError("Expected nonnegative seconds or m:ss")
    return t


def stamp(t):
    minutes, ms = divmod(round(t * 1000), 60000)
    return f"{minutes}:{ms//1000:02}.{ms%1000:03}".rstrip("0").rstrip(".")


def crop_rect(value):
    box = tuple(map(int, value.split(",")))
    if len(box) != 4 or min(box[:2]) < 0 or min(box[2:]) <= 0:
        raise ValueError("Expected x,y,width,height in source pixels")
    return box


def normalize(image, crop):
    if crop:
        x, y, w, h = crop
        if x+w > image.shape[1] or y+h > image.shape[0]:
            raise ValueError("Crop extends outside the source frame")
        image = image[y:y+h, x:x+w]
    if image.shape[:2] == (720, 1280):
        return image
    interpolation = cv2.INTER_AREA if image.shape[0] >= 720 else cv2.INTER_LINEAR
    return cv2.resize(image, (1280, 720), interpolation=interpolation)


def still_times(directory):
    files = []
    for item in directory.iterdir():
        if not item.is_file() or item.suffix.lower() not in STILLS:
            continue
        if re.fullmatch(r"(?:\d+-)?\d+(?:\.\d+)?", item.stem):
            files.append((timestamp(item.stem.replace("-", ":")), item))
    if not files:
        raise ValueError("No stills named m-ss[.sss].jpg or seconds.png")
    files.sort()
    if any(stamp(a[0]) == stamp(b[0]) for a, b in zip(files, files[1:])):
        raise ValueError("Two stills have the same millisecond timestamp")
    return files


def samples(source, start, end, hz):
    """Preserve source timestamps and never duplicate sparse source frames."""
    bucket = -1
    if source.is_dir():
        for index, (t, item) in enumerate(still_times(source)):
            current = math.floor((t-start)*hz + 1e-7)
            if t >= end:
                break
            if t >= start and current > bucket:
                bucket = current
                frame = cv2.imdecode(np.fromfile(item, np.uint8), cv2.IMREAD_COLOR)
                if frame is None:
                    raise ValueError(f"Unreadable still at {stamp(t)}")
                yield index, t, "filename", frame
        return
    if not source.is_file() or source.suffix.lower() not in MOVIES:
        raise ValueError("Supply a local video file or timestamped frame directory")
    video = cv2.VideoCapture(str(source.resolve()))
    try:
        if not video.isOpened():
            raise ValueError("OpenCV could not open this video or codec")
        fps = video.get(cv2.CAP_PROP_FPS)
        index, previous = -1, -1.0
        while video.grab():
            index += 1
            t = video.get(cv2.CAP_PROP_POS_MSEC) / 1000
            clock = "video"
            if not math.isfinite(t) or t < 0 or t <= previous:
                if not math.isfinite(fps) or fps <= 0 or index/fps <= previous:
                    raise ValueError(f"Unusable video timestamps near frame {index}")
                t, clock = index / fps, "fps_estimate"
            previous = t
            if t >= end:
                break
            current = math.floor((t-start)*hz + 1e-7)
            if t >= start and current > bucket:
                bucket = current
                ok, frame = video.retrieve()
                if not ok:
                    raise ValueError(f"Could not decode frame {index}")
                yield index, t, clock, frame
    finally:
        video.release()


def fingerprint(frame):
    """Compare portrait strips after subtracting global brightness shifts."""
    pixels = cv2.resize(frame[33:80, 33:246], (32, 8), interpolation=cv2.INTER_AREA)
    return pixels - pixels.mean(axis=(0, 1), keepdims=True)


def blue_caption(frame):
    """Look for a blue title strip with bright central lettering on a normalized PC HUD."""
    # The title can overlay the boss status icons without moving the queue.
    # Check both the background and the text area to reject plain blue scenes.
    hsv = cv2.cvtColor(frame[66:90, 584:696], cv2.COLOR_BGR2HSV)
    blue = cv2.inRange(hsv, (88, 35, 50), (116, 255, 255))
    bright = cv2.inRange(hsv[:, 30:82], (0, 0, 160), (179, 95, 255))
    return (cv2.countNonZero(blue) >= .55 * blue.size
            and cv2.countNonZero(bright) >= .12 * bright.size
            and int(np.ptp(hsv[:, :, 2])) >= 50)


def classify(current, previous, elapsed, changed):
    if not current:
        return "portrait" if changed else ""
    if not previous or elapsed > 1.25:
        return "counter"
    if current == previous:
        return "held_portrait" if changed else "held"
    if previous.endswith(current):
        return "possible_suffix"
    return "counter"


def draft_row(t, value, cue, flag, caption=False):
    # A counter can be a running subtotal, a previous attack or one of two
    # overlapping displays. Keep even a repeated reading unclassified.
    row = dict.fromkeys(FIELDS, "")
    row.update(time=stamp(t), tag="REVIEW", status="uncertain")
    if cue == "counter":
        row.update(action="Counter reading", damage=value,
                   detail=f"Check the right-hand counter and the preceding animation ({flag}).")
    elif cue == "possible_suffix":
        row.update(action="Possible clipped counter",
                   detail=f"{value} matches the end of the previous reading. Inspect the overlay.")
    elif cue == "held_portrait":
        row.update(action="Upper-left image changed",
                   detail=f"Counter still reads {value}. Check for a held total or another hit.")
    elif cue == "caption":
        held = f" Counter still reads {value}." if value else ""
        row.update(action="Possible blue action caption",
                   detail="Read the title at the top center and check the active portrait." + held)
    else:
        row.update(action="Review frame", detail="Inspect the current portrait, queued actions and skill banner.")
    if caption and cue != "caption":
        row["detail"] += " Check the possible blue caption at the top center."
    return row


def overview(frame, caption):
    tile = np.full((260, 416, 3), 23, np.uint8)
    tile[26:] = cv2.resize(frame, (416, 234), interpolation=cv2.INTER_LINEAR)
    tile[-10:, :52] = 0  # Omit the usual bottom-left account ID.
    cv2.putText(tile, caption, (7, 18), 0, .5, (232, 239, 245), 1, cv2.LINE_AA)
    return tile


def hud(frame, when, value, cue):
    # Preserve the queue, boss, banner, team and both PL display positions
    # at native HUD scale. The middle combat crop supplies targeting context.
    tile = np.full((430, 1380, 3), 23, np.uint8)
    tile[4:74, 4:354] = frame[18:88, 15:365]
    tile[74:426, 4:114] = frame[88:440, 15:125]
    tile[4:174, 360:1050] = frame[:170, 295:985]
    tile[4:174, 1056:1376] = frame[92:262, 960:1280]
    tile[180:426, 120:744] = cv2.resize(frame[87:579, 32:1280], (624, 246), interpolation=cv2.INTER_AREA)
    tile[180:323, 750:1376] = frame[542:685, 75:701]
    tile[329:426, 750:950] = frame[570:667, 870:1070]
    tile[329:426, 956:1376] = frame[436:533, 790:1210]
    for i, label in enumerate([when, f"? {value}" if value else "", cue]):
        cv2.putText(tile, label, (126, 104+i*29), 0, .62, (185, 239, 233), 1, cv2.LINE_AA)
    return tile


class Sheets:
    """Hold only the current page in memory."""
    def __init__(self, out, prefix, columns, rows):
        self.out, self.prefix = out, prefix
        self.columns, self.rows = columns, rows
        self.count, self.page = 0, None

    def add(self, image):
        h, w = image.shape[:2]
        number, cell = divmod(self.count, self.rows*self.columns)
        if not cell:
            self.page = np.zeros((h*self.rows, w*self.columns, 3), np.uint8)
            self.name = f"{self.prefix}-{number+1:03}.jpg"
        row, col = divmod(cell, self.columns)
        self.page[row*h:(row+1)*h, col*w:(col+1)*w] = image
        self.count += 1
        if cell == self.rows*self.columns-1:
            self.flush()
        return self.name, cell+1

    def flush(self):
        if self.page is not None:
            cv2.imencode(".jpg", self.page, [cv2.IMWRITE_JPEG_QUALITY, 94])[1].tofile(self.out/self.name)
            self.page = None


def scan(source, out, start=0., end=math.inf, hz=4., crop=None, zoom=False, adaptive=False):
    if not (0 <= start < end and 0 < hz <= 1000):
        raise ValueError("Require 0 <= start < end and 0 < hz <= 1000")
    if any(p.as_posix().startswith("//") for p in (source, out)):
        raise ValueError("Use local filesystem paths")
    out.mkdir(parents=True, exist_ok=True)
    if any(any(out.glob(name)) for name in ("evidence.tsv", "draft.tsv", "overview-*.jpg", "hud-*.jpg")):
        raise ValueError("Choose a fresh output directory to keep previous results")
    pages = Sheets(out, "overview", 3, 4)
    panels = Sheets(out, "hud", 1, 3)

    def place(frame, when, value, cue):
        label = f"{when}    {cue}" + (f"    ? {value}" if value else "")
        sheet, cell = pages.add(overview(frame, label))
        panel, row = panels.add(hud(frame, when, value, cue)) if zoom else ("", "")
        return sheet, cell, panel, row

    previous, prior, last_time, last_tile = "", None, -math.inf, -math.inf
    observations, draft = [], []
    for index, t, clock, image in samples(source, start, end, hz):
        frame = normalize(image, crop)
        value, flag, distance = read_counter(frame)
        key = fingerprint(frame)
        change = 0.0 if prior is None else float(np.abs(key-prior).mean())
        cue = classify(value, previous, t-last_time, change >= 25)
        caption = blue_caption(frame)
        if caption and cue in ("", "held"):
            cue = "caption"
        label = cue + ("+blue" if caption and cue != "caption" else "")
        if not observations or cue not in ("", "held"):
            draft.append(draft_row(t, value, cue, flag, caption))
        location = ("", "", "", "")
        if not adaptive or cue not in ("", "held") or t-last_tile >= 1:
            location = place(frame, stamp(t), value, label)
            last_tile = t
        observations.append([stamp(t), index, clock, value, flag, distance,
                             round(change, 1), cue, "blue" if caption else "", *location])
        previous, prior, last_time = value, key, t
    if not observations:
        raise ValueError("No frames within the requested time bounds")
    if last_tile != last_time:  # Include the last sampled HUD even in a quiet final stretch.
        observations[-1][-4:] = place(frame, stamp(t), value, label)
    pages.flush()
    panels.flush()
    with (out/"evidence.tsv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter="\t", lineterminator="\n")
        writer.writerow(EVIDENCE)
        writer.writerows(observations)
    with (out/"draft.tsv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(draft)
    return len(observations), pages.count, len(draft)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("-o", "--out", type=Path, required=True)
    parser.add_argument("--start", type=timestamp, default=0.)
    parser.add_argument("--end", type=timestamp, default=math.inf)
    parser.add_argument("--hz", type=float, default=4.)
    parser.add_argument("--crop", type=crop_rect, help="x,y,width,height of the gameplay area")
    parser.add_argument("--hud", action="store_true", help="Also save enlarged HUD sheets")
    parser.add_argument("--adaptive", action="store_true", help="Thin quiet sections of sheets to 1 Hz")
    args = parser.parse_args()
    now = time.perf_counter()
    try:
        counts = scan(args.source, args.out, args.start, args.end, args.hz, args.crop, args.hud, args.adaptive)
    except (OSError, ValueError, cv2.error) as error:
        parser.error(str(error))
    print(f"{counts[0]} samples, {counts[1]} tiles, {counts[2]} review rows in {time.perf_counter()-now:.2f}s.")
    print("Draft observations are uncertain. Verify against the footage before counting actions.")
