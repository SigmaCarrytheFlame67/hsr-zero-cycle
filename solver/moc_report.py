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
    arg = row.get("command", ("", -1, None))[2]
    if label in TITLE:
        return TITLE[label]
    if label.startswith("nova_manual via"):
        name = SHORT[label[-1]]
        return "Nova's Assist" if label[-1] == "H" else f"Nova via {name}"
    if label.startswith("Mem support"):
        return "Mem supports " + SHORT.get(ALLY_NAMES.get(arg, "H"), "Mem")
    if label.startswith(COMMANDS[:4]):
        who, cmd = label.split(" ", 1)
        if cmd == "assist":
            return f"{SHORT[who]} calls Nova" if who != "H" else "Himeko self Assist"
        if who == "T" and cmd in ("skill", "ult"):
            ally = SHORT[ALLY_NAMES.get(arg, "H")]
            return f"Tingyun {cmd.title()} → {ally}"
        if who == "R" and cmd == "basic" and arg in (-1, None):
            return "Trailblazer + Mem Basic"
        if cmd == "basic" or (who == "W" and cmd == "skill"):
            if arg is not None and arg <= -10:
                index = -10 - arg
                target = row["enemies"][index][0]
                if index and row["wave"] == 2:
                    target += f" #{index}"
            else:
                target = "Rebel" if row["wave"] == 1 else "Hoolay"
            return f"{SHORT[who]} {cmd.title()} → {target}"
        return f"{SHORT[who]} {cmd.title()}"
    return label.replace(" -> ", " → ")


def timing(row):
    """Only annotate Ultimate windows that a player could otherwise miss."""
    if row.get("command", ("",))[0] != "ult":
        return ""
    pending = row.get("pending", "").removeprefix("kit_auto:")
    if pending == "nova_manual":
        return "before Assist damage"
    if pending in TITLE:
        return "before " + TITLE[pending]
    if row["reserved"] >= 0:
        actor = SHORT[ALLY_NAMES[row["reserved"]]]
        return f"on {actor}’s " + ("extra turn" if row["extra"] else "turn")
    prior = row["prior"]
    if prior.startswith("Aha "):
        return "after Aha"
    if prior.startswith(("Eclipse Skill01", "Sableclaw Skill01")):
        return "after the wolf attacks"
    if prior.startswith("Summon "):
        return "after both wolves arrive" if "," in prior else "after the wolf arrives"
    if prior.startswith("Mem support"):
        return "after Mem Support"
    if prior.startswith("nova_manual"):
        return "after Assist damage"
    if prior.startswith("Enter wave"):
        return "on entry"
    if prior.startswith(COMMANDS[:4]):
        who, what = prior.split(" ", 1)
        if what in ("extra", "turn"):
            return ""
        return "after " + SHORT[who] + " " + what.title()
    return "after " + TITLE.get(prior, prior.partition(" -> ")[0])


def input_name(row):
    cue = timing(row)
    return move(row) + (f" ({cue})" if cue else "")


def inputs(sim):
    """Short printable rotation. The count excludes automatic effects."""
    last = None
    for n, row in enumerate(visible(sim.trace, inputs=True), 1):
        wave, phase = row["wave"], row["phase"]
        if (wave, phase) != last:
            yield "Wave 1" if wave == 1 else f"Wave 2 · Bar {phase}"
            last = (wave, phase)
        yield f"{n:2}. {row['av']:7.3f}  {input_name(row)}"


def visible(trace, *, inputs=False):
    for row in trace:
        label = row["label"]
        if label.endswith((" turn", " extra")) or label == "Mem ready":
            continue
        if not inputs or is_command(label):
            yield row


def replay_status(s, blocked):
    """First reason why the saved timeline cannot continue on these rolls."""
    if blocked is None:
        return "Simulated clear" if s.victory else (s.stop or "Inputs exhausted")
    kind, actor, _ = blocked
    if kind == "wait":
        return "A different decision was required"
    name = "Mem" if kind == "support" else SHORT[ALLY_NAMES[actor]]
    label = f"{name} {kind.title()} unavailable"
    if kind == "ult" and s.energy[actor] < s.units[actor].max_energy:
        label += f" ({s.energy[actor]:.3f}/{s.units[actor].max_energy:g})"
    return label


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
    return (f"[W{row['wave']} · {row['av']:7.3f} AV] {input_name(row):32} "
            + " ".join(f"{e:6.2f}" for e in row["energy"])
            + f"  {row['sp']} SP  Mem {row['mem']:3.0f}%  {row['dec']}/9 {row['verdict']}/2"
            + (f"  {int(row['dmg']):,}" if row["dmg"] else ""))


def target_names(slots):
    return ", ".join(ALLY_NAMES.get(x, "enemy") for x in slots) or "—"
