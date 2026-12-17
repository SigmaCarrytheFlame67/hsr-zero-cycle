import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


class CommandLine(unittest.TestCase):
    def test_redirected_windows_output(self):
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "report.json"
            printed = subprocess.check_output(
                [
                    sys.executable,
                    "-B",
                    str(Path(__file__).with_name("zero.py").resolve()),
                    "gear",
                    "--first",
                    "--out",
                    str(output),
                ],
                cwd=tmp,
                env=dict(os.environ, PYTHONIOENCODING="cp1252"),
            )
            self.assertIn(b"FOUND", printed)
            self.assertIn(b"->", printed)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "FOUND")
            self.assertEqual(report["best"]["battle"]["rotation"][-1]["after"]["phase"], "cleared")


if __name__ == "__main__":
    unittest.main()
