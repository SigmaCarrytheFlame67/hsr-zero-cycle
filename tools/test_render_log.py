"""Website export checks. These tests require only the Python standard library."""
import html
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/hsr-combat-log/scripts"))
try:
    import render_log
finally:
    sys.path.pop(0)


def event(**updates):
    row = dict.fromkeys(render_log.FIELDS, "")
    row.update(time="0:10.5–0:11", tag="TURN", actor="Ally", action="Skill", status="seen")
    row.update(updates)
    return row


def payload(page):
    match = re.search(r'<script id="payload" type="application/json">(.*?)</script>', page, re.S)
    return json.loads(match[1])


class TestRenderLog(unittest.TestCase):
    def test_clock_precision_survives_all_exports(self):
        clocks = ["2000", "2000.0", "36.75", "0.00", "0"]
        rows = [event(av=av) for av in clocks]
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "battle.txt"
            render_log.export(rows, out, "Battle", "", with_json=True, with_html=True)
            lines = out.read_text(encoding="utf-8").splitlines()
            self.assertEqual(lines, json.loads(out.with_suffix(".json").read_text(encoding="utf-8")))
            data = payload(out.with_suffix(".html").read_text(encoding="utf-8"))
        self.assertEqual([row["av"] for row in data["events"]], clocks)
        for av, line, record in zip(clocks, lines, data["events"], strict=True):
            self.assertTrue(line.startswith(f"[AV {av}] [TURN]"))
            self.assertEqual(line, record["line"] + "  [0:10.5–0:11]")
            self.assertEqual(record["start"], 10.5)
        self.assertTrue(render_log.format_event(event()).startswith("[AV ?]"))
        self.assertTrue(render_log.format_event(event(tag="TECH")).startswith("[PRE]"))

    def test_html_escapes_title_and_keeps_user_text_in_json(self):
        title = 'Stage <One> & "Two" @@DATA@@'
        text = '</script><span>星神★阿哈 & @@TITLE@@</span>'
        source = "https://example.org/fight?a=1&b=2"
        page = render_log.render_html([event(actor=text, detail=text)], title, source)
        self.assertIn(f"<h1>{html.escape(title)}</h1>", page)
        self.assertNotIn(text, page)
        data = payload(page)
        self.assertEqual(data["source"], source)
        self.assertEqual(data["events"][0]["actor"], text)
        self.assertEqual(data["events"][0]["detail"], text)
        self.assertIn(text, data["events"][0]["line"])

    def test_source_must_be_http_or_https(self):
        for source in ("file:///local.mp4", "relative.mp4", "https:///missing-host"):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, "source"):
                render_log.render_html([event()], "Battle", source)


if __name__ == "__main__":
    unittest.main()
