"""Validate a timestamped HSR observation ledger and export website-style lines."""
import argparse
import csv
import html
import json
import math
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

FIELDS = "time phase av tag actor action target damage detail status".split()
STATUS = {"seen", "queued", "inferred", "uncertain"}
TAG = re.compile(r"[A-Za-z0-9_+-]+")
STAMP = re.compile(r"(\d+):([0-5]\d(?:\.\d+)?)")


def seconds(text):
    match = STAMP.fullmatch(text)
    if not match:
        raise ValueError(f"Expected m:ss[.sss], got {text!r}")
    return int(match[1]) * 60 + float(match[2])


def interval(text):
    parts = re.split(r"\s*[-–]\s*", text)
    a, b = seconds(parts[0]), seconds(parts[-1])
    if len(parts) > 2 or a > b:
        raise ValueError(f"Invalid time range {text}")
    return a, b


def read_events(path):
    rows = []
    last_start = -1
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE)
        if reader.fieldnames != FIELDS:
            raise ValueError("Expected TSV header " + repr("\t".join(FIELDS)))
        for line, r in enumerate(reader, start=2):
            try:
                if None in r or None in r.values():
                    raise ValueError("Expected exactly ten tab-separated fields")
                r = {k: v.strip() for k, v in r.items()}
                start, end = interval(r["time"])
                if start < last_start:
                    raise ValueError("Time moved backwards")
                last_start = start
                if not r["action"] or not TAG.fullmatch(r["tag"]):
                    raise ValueError("Missing action or invalid tag")
                if r["av"] and not math.isfinite(float(r["av"])):
                    raise ValueError("Invalid AV")
                if r["status"] not in STATUS:
                    raise ValueError("Unknown status")
                if (r["tag"] == "QUEUE") != (r["status"] == "queued"):
                    raise ValueError("Queued events must use tag QUEUE and status queued")
                if r["damage"]:
                    if r["tag"] == "QUEUE" or not r["damage"].isdecimal():
                        raise ValueError("Damage requires an executed event and integer digits")
                if r["status"] in {"inferred", "uncertain"} and not r["detail"]:
                    raise ValueError("Explain any inference or uncertainty in detail")
                if rows and r == rows[-1]:
                    raise ValueError("Duplicate row")
                rows.append(r)
            except ValueError as exc:
                raise ValueError(f"{path} line {line} • {exc}") from exc
    if not rows:
        raise ValueError("No observations")
    return rows


def format_event(row, timestamp=True):
    r = row
    # Keep the precision of the displayed clock, including any trailing zeros.
    av = f"[AV {r['av']}]" if r["av"] else ("[PRE]" if r["tag"] == "TECH" else "[AV ?]")
    actor = (r["actor"] + " ") if r["actor"] else ""
    action = f'[{r["tag"]}] {actor}{r["action"]}'
    if r["tag"] == "PHASE":
        action = "=== " + actor + r["action"].upper() + " ==="
    if r["target"]:
        action += " -> " + r["target"]
    if r["damage"]:
        action += f" ({int(r['damage']):,} DMG)"
    if r["detail"]:
        action += "  " + r["detail"]
    if r["status"] in {"inferred", "uncertain"}:
        action += " [" + r["status"].upper() + "]"
    return f"{av} {action}" + (f"  [{r['time']}]" if timestamp else "")


def render_html(rows, title, source):
    if source:
        parsed = urlsplit(source)
        if parsed.scheme not in ("https", "http") or not parsed.hostname:
            raise ValueError("Provide an http(s) source link or omit it")
    template = (Path(__file__).resolve().parent.parent / "references" / "viewer.html").read_text(encoding="utf-8")
    records = [dict(r, line=format_event(r, False), start=interval(r["time"])[0]) for r in rows]
    data = json.dumps({"events": records, "source": source}, ensure_ascii=False).replace("<", r"\u003c")
    values = {"TITLE": html.escape(title), "DATA": data}
    return re.sub(r"@@(TITLE|DATA)@@", lambda match: values[match[1]], template)


def export(rows, out, title, source, with_html=False, with_json=False):
    lines = [format_event(row) for row in rows]
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if with_html:
        content = render_html(rows, title, source)
        out.with_suffix(".html").write_text(content, encoding="utf-8", newline="\n")
    if with_json:
        out.with_suffix(".json").write_text(json.dumps(lines, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf-8", newline="\n")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("-o", "--out", type=Path)
    parser.add_argument("--title", default="Honkai Star Rail • Battle log")
    parser.add_argument("--source", default="")
    parser.add_argument("--html", action="store_true")
    parser.add_argument("--json", action="store_true", help="Also export the website's array of step strings")
    args = parser.parse_args()
    try:
        events = read_events(args.ledger)
        output = args.out or args.ledger.with_suffix(".log")
        if output.suffix.lower() not in {".txt", ".log"} or output.resolve() == args.ledger.resolve():
            raise ValueError("Select a .txt or .log output distinct from the source ledger")
        export(events, output, args.title, args.source, args.html, args.json)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"{len(events)} rows. Observed tags", dict(Counter(e["tag"] for e in events if e["status"] == "seen")))
    print("Evidence", dict(Counter(e["status"] for e in events)))
