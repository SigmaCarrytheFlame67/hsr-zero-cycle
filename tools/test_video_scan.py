"""Local video indexing tests. Run in an environment with numpy and OpenCV."""
import csv
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    import cv2
    import numpy as np
except ImportError:
    raise unittest.SkipTest("Install OpenCV and numpy to run the video tests")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/hsr-combat-log/scripts"))
try:
    import render_log
    import scan
finally:
    sys.path.pop(0)


def evidence(output):
    with (output/"evidence.tsv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


class TestVideoScan(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.output = self.root / "review"
        self.still = np.full((90, 160, 3), 85, dtype=np.uint8)

    def stills(self, *names):
        for name in names:
            cv2.imencode(".png", self.still)[1].tofile(self.root / (name + ".png"))

    def test_numeric_still_times_sparse_input_and_end_boundary(self):
        self.stills("10-00", "1-00.025", "59.875", "1-00.75", "1-01", "2-50")
        found = list(scan.samples(self.root, 59.875, 61, 10))
        self.assertEqual([row[1] for row in found], [59.875, 60.025, 60.75])
        self.assertEqual([scan.stamp(row[1]) for row in found], ["0:59.875", "1:00.025", "1:00.75"])
        self.assertEqual(scan.stamp(119.99999), "2:00")
        self.assertEqual(scan.timestamp("3:14.025"), 194.025)

    def test_duplicate_timestamps_invalid_range_and_unusable_crop(self):
        self.stills("1-00", "60.000")
        with self.assertRaisesRegex(ValueError, "same millisecond"):
            scan.still_times(self.root)
        for value in ("nan", "inf", "-1", "2:60"):
            with self.assertRaises(ValueError):
                scan.timestamp(value)
        for args in ({"hz": 0}, {"start": 1, "end": 1}, {"hz": float("nan")}):
            with self.assertRaises(ValueError):
                scan.scan(self.root, self.output, **args)
        with self.assertRaisesRegex(ValueError, "outside"):
            scan.normalize(self.still, scan.crop_rect("0,0,400,99"))
        self.assertEqual(scan.normalize(self.still, (0, 0, 160, 90)).shape, (720, 1280, 3))

    def test_video_sampling_and_renderer_without_meter_assumptions(self):
        movie = self.root / "neutral.avi"
        writer = cv2.VideoWriter(str(movie), cv2.VideoWriter_fourcc(*"MJPG"), 12., (160, 90))
        if not writer.isOpened():
            self.skipTest("MJPEG encoder unavailable")
        try:
            for i in range(24):
                writer.write(np.full_like(self.still, 10*i))
        finally:
            writer.release()
        count, tiles, _ = scan.scan(movie, self.output, start=.25, end=1.5, hz=4, zoom=True, adaptive=True)
        self.assertEqual((count, tiles), (5, 2))
        samples = evidence(self.output)
        self.assertEqual([int(row["frame"]) for row in samples], [3, 6, 9, 12, 15])
        self.assertEqual([row["time"] for row in samples], ["0:00.25", "0:00.5", "0:00.75", "0:01", "0:01.25"])
        for sheet in ("overview-001.jpg", "hud-001.jpg"):
            self.assertTrue((self.output / sheet).is_file())
        draft = render_log.read_events(self.output / "draft.tsv")
        self.assertTrue(all(r["status"] == "uncertain" and not r["actor"] and not r["av"] for r in draft))
        self.assertFalse(any(r["damage"] for r in draft))
        self.assertIn("[AV ?]", render_log.format_event(draft[0]))

    def test_held_totals_suffixes_and_repeated_hits(self):
        self.stills("0", ".ignored", "0.25", "0.5", "0.75", "1", "1.25", "1.5", "4")
        values = ["1344818", "44818", "371275", "371275", "", "371275", "371275", "371275"]
        with patch.object(scan, "read_counter", side_effect=[(n, "test", 0) for n in values]):
            scan.scan(self.root, self.output)
        rows = evidence(self.output)
        self.assertEqual(rows[1]["cue"], "possible_suffix")
        self.assertEqual(rows[1]["counter"], "44818")
        draft = render_log.read_events(self.output / "draft.tsv")
        self.assertEqual([r["damage"] for r in draft if r["damage"]], ["1344818", "371275", "371275", "371275"])
        self.assertEqual(scan.classify("50", "50", .25, True), "held_portrait")
        self.assertEqual(scan.classify("", "", .25, True), "portrait")
        with self.assertRaisesRegex(ValueError, "fresh output"):
            scan.scan(self.root, self.output)

    def test_adaptive_sheets_keep_both_ends_of_a_quiet_scene(self):
        self.stills("1-30", "1-30.25", "1-30.5")
        count, tiles, _ = scan.scan(self.root, self.output, adaptive=True)
        self.assertEqual((count, tiles), (3, 2))
        self.assertEqual([r["cell"] for r in evidence(self.output)], ["1", "", "2"])

    def test_caption_requires_both_a_blue_strip_and_bright_lettering(self):
        frame = np.zeros((720, 1280, 3), dtype=np.uint8)
        for color in ((180, 85, 20), (230, 190, 165), (60, 60, 210)):
            frame[64:92, 536:744] = color
            self.assertFalse(scan.blue_caption(frame))
        cv2.putText(frame, "ATK", (619, 86), 0, .7, (255, 255, 255), 2, cv2.LINE_AA)
        self.assertFalse(scan.blue_caption(frame))  # Red background.
        frame[64:92, 536:744] = (180, 85, 20)
        cv2.putText(frame, "ATK", (619, 86), 0, .7, (255, 255, 255), 2, cv2.LINE_AA)
        self.assertTrue(scan.blue_caption(frame))

    def test_adaptive_caption_with_quiet_portrait_new_and_held_counters(self):
        self.still = np.zeros((720, 1280, 3), dtype=np.uint8)
        self.stills("0", "1")
        self.still[64:92, 536:744] = (180, 85, 20)
        cv2.putText(self.still, "ATK", (619, 86), 0, .7, (255, 255, 255), 2, cv2.LINE_AA)
        self.stills("0.25", "0.50", "0.75")
        values = ["", "", "91000", "91000", ""]
        with patch.object(scan, "read_counter", side_effect=[(v, "test", 0) for v in values]):
            counts = scan.scan(self.root, self.output, adaptive=True, zoom=True)
        self.assertEqual(counts, (5, 5, 4))
        indexed = evidence(self.output)
        self.assertEqual([r["caption"] for r in indexed], ["", "blue", "blue", "blue", ""])
        self.assertEqual([r["cue"] for r in indexed], ["", "caption", "counter", "caption", ""])
        self.assertTrue(all(r["overview"] and r["hud"] for r in indexed))
        draft = render_log.read_events(self.output / "draft.tsv")
        self.assertEqual([r["damage"] for r in draft], ["", "", "91000", ""])
        self.assertTrue(all(r["status"] == "uncertain" and not r["actor"] for r in draft))
        self.assertIn("Counter still reads 91000", draft[-1]["detail"])

    def test_archived_blue_titles_preserve_counter_cues_and_quiet_actions(self):
        source = ROOT / "archive/legacy_solver/frames/phase2/video_1s"
        if not (source / "2-24.jpg").is_file():
            self.skipTest("Archived validation frames unavailable")
        count, tiles, _ = scan.scan(source, self.output, start=133, end=155)
        self.assertEqual((count, tiles), (22, 22))
        rows = evidence(self.output)
        self.assertEqual([r["time"] for r in rows if r["caption"] == "blue"],
                         ["2:16", "2:17", "2:24", "2:33"])
        self.assertTrue(all(r["overview"] for r in rows))
        indexed = {r["time"]: r for r in rows}
        draft = {r["time"]: r for r in render_log.read_events(self.output / "draft.tsv")}
        for t in ("2:24", "2:33"):
            self.assertEqual(indexed[t]["cue"], "caption")
            self.assertIn("caption", draft[t]["action"])
            self.assertEqual(draft[t]["damage"], "")
        for t in ("2:16", "2:17"):
            self.assertEqual(indexed[t]["cue"], "counter")
            self.assertIn("caption", draft[t]["detail"])
        self.assertEqual([r["counter"] for r in rows if r["counter"]],
                         ["171229", "493632", "350627", "217274", "137137",
                          "137137", "466505", "466505", "356206"])

    def test_archived_overlays_are_review_hints(self):
        source = ROOT / "archive/legacy_solver/frames/phase2/video_1s"
        if not (source / "2-38.jpg").is_file():
            self.skipTest("Archived validation frames unavailable")
        scan.scan(source, self.output, start=158, end=181)
        indexed = {r["time"]: r for r in evidence(self.output)}
        self.assertEqual(indexed["2:38"]["counter"], "3490771")
        for t in ("2:41", "2:59"):
            self.assertEqual(indexed[t]["cue"], "possible_suffix")
        for t in ("2:54", "3:00"):
            self.assertEqual(indexed[t]["counter"], "371275")
            self.assertEqual(indexed[t]["cue"], "counter")
        self.assertEqual(indexed["2:50"]["overview"], "overview-002.jpg")
        self.assertTrue(all(r["status"] == "uncertain" for r in render_log.read_events(self.output/"draft.tsv")))


if __name__ == "__main__":
    unittest.main()
