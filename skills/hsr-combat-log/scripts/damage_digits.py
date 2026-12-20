"""Fast, local candidates for the right-edge yellow HSR damage counter.

Input is a gameplay rectangle normalized to 1280x720. These are digit shape
descriptors (6x10 foreground coverage from 0 to 9), not time- or fight-specific
damage lookups. Both sets were estimated from ten early archived HUD samples
at 1:35–2:03 in BV1ThsT6aE5P, prior to the phase-two counter evaluation.
Scores are distances between shapes, not calibrated probabilities.
"""
import cv2
import numpy as np


def prototypes(rows):
    return np.array([[int(x) for x in line] for line in rows.split()], dtype=np.float32) / 9


TIGHT = prototypes("""
268872894497981089981089981089981089981089981089795597169861
147876788999321999001999001899001899001999001999001898001897
278872894497660198000397001893006950049700298100796443899997
268872794498550189000199005894002697000188560188794598179972
006710019600049300079100196471493591791591997897555895000591
787664983221970000985540998897331199000199430199993498389983
004830018810059400189210599872894597991198991198795597168872
689886883498440396000792002970006940019810049600079300197000
269961894596980199882397499993794696880198880198895596169961
269961894497981088981089796599279995002981005940018810049300
""")
SLOT = prototypes("""
047750296593392194392194392194392194392194392194296593048850
025400189810136810006810215811425813106810005810005800004600
047740296692381293000492331881424931128601078100297441399992
047840395692251393210392734871842791210392361392395692058840
004500018500039300168012186552393771691770798995234882000550
166540395430391000394422399991131392001392251392396692046630
002410007700029400059101189850396692492293492293296692047740
156662395593151491000770321951324922007700019500049200045000
048840395682491394392493199971296791391393391393395692059840
038840296582392193392193296593059981001960004920007700018300
""")


def match(mask, shapes):
    profile = cv2.resize(mask.astype(np.float32), (6, 10), interpolation=cv2.INTER_AREA)
    distances = np.abs(shapes - profile.ravel()).mean(axis=1)
    i, j = distances.argsort()[:2]
    return float(distances[i]), str(i), float(distances[j] - distances[i])


def rightmost(mask):
    """Trace a run of similarly sized connected digits from the right."""
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    boxes = []
    for index, (x, y, w, h, pixels) in enumerate(stats[1:].tolist(), 1):
        if (21 < h < 57 and 0.09 < w/h < 0.77 and pixels > h*w*0.24
                and abs(y + h/2 - mask.shape[0]/2) < 17):
            boxes.append((x, y, w, h, index))
    accepted = []
    for x, y, w, h, index in sorted(boxes, reverse=True):
        if not accepted:
            if mask.shape[1] - x - w > 25:
                continue
        elif abs(h - height) > height * 0.23 or left - x - w > height * 0.49:
            break
        accepted.append(match(labels[y:y+h, x:x+w] == index, TIGHT))
        left, height = x, h
    return accepted


def masks(crop):
    b, g, r = crop.transpose(2, 0, 1).astype(np.int16)
    yellow = r-b
    spread = np.abs(r-g)
    for r0, g0, b0, yellow0, spread0 in (
        (198,190,68,26,41), (173,160,55,13,56), (140,134,41,11,48),
        (216,202,85,30,36), (120,104,50,25,48), (206,195,70,14,41),
        (180,171,70,2,50), (144,124,70,8,65), (56,51,27,7,22),
    ):
        yield ((r>r0) & (g>g0) & (b>b0) & (yellow>yellow0) & (spread<spread0)).astype(np.uint8)


def grid(gray, layers, pitch, right, y1, y2, alternate=False):
    """Read fixed columns independently, even when effects touch a digit."""
    digits = []
    for i in range(10):
        col = np.s_[y1:y2, round(right-(i+1)*pitch):round(right-i*pitch)]
        samples = [m[col] for m in layers[:4]]
        cell = gray[col]
        if np.ptp(cell) > (5 if alternate else 18):
            samples.append(cv2.threshold(cell, 0, 1, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1])
            threshold = np.maximum(0.46*cell.max(axis=1) + 0.54*cell.min(axis=1), cell.mean(axis=1)-9)
            samples.append(cell > threshold[:, None])
            if alternate:
                for fraction in (.50, .60):
                    threshold = fraction*cell.max(axis=1) + (1-fraction)*cell.min(axis=1)
                    samples.append(cell > threshold[:, None])
        result = min(match(m, SLOT) for m in samples)
        if result[0] > .215:
            break
        digits.append(result)
    return digits


def read_counter(frame):
    """Return a tentative value, review flag and shape distance. Never an action."""
    roi = frame[123:184, 1024:1280]
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    layers = list(masks(roi))
    candidates = {}

    def record(digits, method):
        if len(digits) < 3:
            return
        value = "".join(d[1] for d in reversed(digits))
        err = max(d[0] for d in digits)
        margin = min(d[2] for d in digits)
        if value.startswith("0") or err > .215:
            return
        score = err + max(0, .04-margin)
        methods = candidates.setdefault(value, {})
        methods[method] = min(score, methods.get(method, 1.0))

    for layer in layers:
        record(rightmost(layer), "contours")
    # The UI animates a running total and then a larger settled counter.
    for shape in [(16.5,245.5,9,37), (24.7,243,11,53), (24.7,244,11,53)]:
        record(grid(gray, layers, *shape), "slots")
    if not candidates or min(min(m.values()) for m in candidates.values()) > .15:
        # The beginning of an Ult can tint the previous counter almost invisible.
        for plane in cv2.split(roi):
            record(grid(plane, layers, 16.5, 245.5, 9, 37, alternate=True), "faded")
    if not candidates:
        return "", "", ""
    # Overlays may hide a leading digit. Retain a longer consistent candidate,
    # but surface disagreement for visual review.
    choices = [v for v in candidates if not any(other.endswith(v) and other != v for other in candidates)]
    best = min(choices, key=lambda v: min(candidates[v].values()))
    score = min(candidates[best].values())
    reason = "two_reads" if {"slots", "contours"} <= candidates[best].keys() else "check_leading_digit"
    if score > .15 or any(v != best and min(candidates[v].values()) < score+.025 for v in choices):
        reason = "check_shape"
    return best, reason, round(score, 3)
