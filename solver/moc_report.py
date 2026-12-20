"""Compact player-facing names and reports shared by the CLI and local site."""
from __future__ import annotations

from moc_stage import ALLY_NAMES

TITLE = {
    "nova_entry": "Nova's free Skill",
    "nova_decimation": "Auto Decimation",
    "nova_verdict": "Auto Verdict",
    "nova_restart": "Resume Starblazer",
}
SHORT = {"H": "Himeko", "W": "Welt", "R": "Trailblazer", "T": "Tingyun"}
ACTIONS = {"A": "Assist", "U": "Ult", "B": "Basic", "S": "Skill", "M": "Support"}
COMMANDS = ("H ", "W ", "R ", "T ", "Mem support ")


def is_command(label):
    return label.startswith(COMMANDS) and not label.endswith((" turn", " extra"))


def move(row):
    label = row["label"]
    if label in TITLE:
        return TITLE[label]
    if label.startswith("nova_manual via"):
        name = SHORT[label[-1]]
        return "Nova's Assist" if label[-1] == "H" else f"Nova via {name}"
    if label.startswith("Mem support"):
        return "Mem supports Himeko"
    if label.startswith(COMMANDS[:4]):
        who, cmd = label.split(" ", 1)
        if cmd == "assist":
            return f"{SHORT[who]} calls Nova" if who != "H" else "Himeko self Assist"
        if who == "T" and cmd in ("skill", "ult"):
            return f"Tingyun {cmd.title()} → Himeko"
        if who == "R" and cmd == "basic":
            return "Trailblazer + Mem Basic"
        if cmd == "basic" or (who == "W" and cmd == "skill"):
            target = "Rebel" if row["wave"] == 1 else "Hoolay"
            return f"{SHORT[who]} {cmd.title()} → {target}"
        return f"{SHORT[who]} {cmd.title()}"
    return label.replace(" -> ", " → ")


def visible(trace, *, inputs=False):
    for row in trace:
        label = row["label"]
        if label.endswith((" turn", " extra")) or label == "Mem ready":
            continue
        if not inputs or is_command(label):
            yield row


def reason(result):
    if result.clear:
        return "Simulated clear"
    first, _, rest = result.reason.partition(" ")
    if len(first) == 2 and first[0] in SHORT and first[1] in ACTIONS:
        rest = rest.replace("unavailable on ", "unavailable during ")
        if rest[-1:] in SHORT:
            rest = rest[:-1] + SHORT[rest[-1]] + "'s turn"
        return f"{SHORT[first[0]]} {ACTIONS[first[1]]} {rest}"
    return result.reason


def format_line(row):
    return (f"[W{row['wave']} · {row['av']:7.3f} AV] {move(row):32} "
            + " ".join(f"{e:6.2f}" for e in row["energy"])
            + f"  {row['sp']} SP  Mem {row['mem']:3.0f}%  {row['dec']}/9 {row['verdict']}/2"
            + (f"  {int(row['dmg']):,}" if row["dmg"] else ""))


def target_names(slots):
    return ", ".join(ALLY_NAMES.get(x, "enemy") for x in slots) or "—"
