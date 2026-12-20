"""A bounded, single-seed Hoolay replay view for the existing local server."""
from __future__ import annotations

from html import escape
from math import floor
from pathlib import Path
from string import Template
from time import perf_counter
from urllib.parse import parse_qs, urlencode

from moc import WAIT
from moc_builds import team
from moc_replay import replay
from moc_report import input_name, is_command, reason, visible, target_names, SHORT
from moc_search import checked_search, load, remaining, try_path
from moc_stage import NAMES

PLANS = {f"plan{i}": i for i in (186, 1, 16, 181, 28)}
MODES = {"video": "Showcase inputs", "search": "Find a rotation",
         "settle": "Search · finish Assists and avoid Moon Rage",
         **{key: f"Replay route {seed}" for key, seed in PLANS.items()}}
GEAR = {"hands": "Combat hypothesis · 180.852 SPD", "card": "End card · 182.852 SPD"}
ROLLS = {"none": "Roll all targets", "enemies": "Fix wolves and enemy targets",
         "example": "Also fix Aha bounces"}
RESET = {"normal": "Normal reset", "carry": "Test late break and carry"}
PAGE = Template(Path(__file__).with_name("moc.html").read_text(encoding="utf-8"))


def _options(options, key):
    if key not in options:
        raise ValueError(f"Unsupported setting {key!r}")
    return "".join(f'<option value="{v}"' + (" selected" if v == key else "") + f">{text}</option>"
                   for v, text in options.items())


def _event(row, number):
    player = is_command(row["label"])
    info = []
    if row["dmg"]:
        info.append(f'{int(row["dmg"]):,} damage')
    if row["gains"]:
        gains = " · ".join(f'{"HWRT"[i]} +{actual:.2f}' for i, _, _, actual in row["gains"])
        info.append("Energy gained  " + gains)
    for name, hp, toughness, av in row["enemies"]:
        if hp > 0:
            info.append(f"{name}  {int(hp):,} HP · {toughness:g} Toughness · {av:.2f} AV")
    info.append("Team HP  " + " / ".join(str(floor(h)) for h in row["hp"]))
    info.append(f'Punchline {row["points"]} · Decimation {row["dec"]}/9 · Verdict {row["verdict"]}/2')
    if row["wave"] == 2:
        info.append(f'Moon Rage · Irate {row["irate"]}/8' if row["moon"]
                    else f'Bloodlust {row["bloodlust"]}/6')
    detail = "<br>".join(escape(s) for s in info)
    name = escape(input_name(row))
    n = f"{number:02d}" if player else "·"
    cells = "".join(f'<td>{x:.1f}</td>' for x in row["energy"])
    return (f'<tr class="{"command" if player else "auto"}"><td>{n}</td>'
            f'<td>{row["av"]:.3f}</td><td><details><summary>{name}</summary>'
            f'<div class="more">{detail}</div></details></td>{cells}'
            f'<td>{row["sp"]}</td><td>{row["mem"]:.0f}%</td></tr>')


def _events(trace):
    chunks, wave, phase, n = [], 0, 0, 0
    for row in visible(trace):
        if (wave, phase) != (row["wave"], row["phase"]):
            wave, phase = row["wave"], row["phase"]
            label = "Rocking Rebel & Decaying Shadow" if wave == 1 else f"Hoolay · Bar {phase}"
            chunks.append(f'<tr class="section"><th colspan="9">Wave {wave} / {label}</th></tr>')
        n += int(is_command(row["label"]))
        chunks.append(_event(row, n))
    return "".join(chunks)


def _run(mode, gear, seed, condition, carry):
    if mode == "video":
        result = replay(seed, alternate=gear == "hands", condition=condition,
                        carry_break=carry, limbo_stance=carry)
        note = ("All 50 commands resolved" if result.clear else
                f"Stopped after {result.completed} of 50 commands")
        if condition != "none":
            note += " · Targets fixed in part"
        if carry:
            note += " · Experimental phase carry"
        return result.sim, reason(result), note, "Fixed showcase inputs."
    if condition != "none" or carry:
        raise ValueError("Search and saved plans require random targets and normal reset")
    units = team(alternate=gear == "hands")
    if mode in ("search", "settle"):
        start = perf_counter()
        result = checked_search(units, seed, finish_assists=mode == "settle",
                                avoid_rage=mode == "settle")
        s = result.node.state
        n = sum(x != WAIT for x in result.node.path)
        note = f"{n} commands · {result.expanded:,} options · {perf_counter()-start:.2f} s"
        if not s.victory:
            note += f" · {remaining(s):,.0f} HP left"
        method = "Finish Assists and avoid Moon Rage" if mode == "settle" else "New search"
        return (s, "Simulated clear" if s.victory else "No clear found within search limits",
                note, f"{method} · width 10. Replayed with the same seed. Other routes may exist.")
    folder = Path(__file__).resolve().parents[1] / "docs" / "moc"
    settings, path = load(folder / f"card-{PLANS[mode]}.json")
    s, n, blocked = try_path(units, seed, path, record=True)
    label = "Simulated clear" if s.victory else (s.stop or "Inputs exhausted")
    if blocked is not None:
        kind, actor, _ = blocked
        if blocked == WAIT:
            label = "A different decision was required"
        else:
            name = "Mem" if kind == "support" else SHORT["HWRT"[actor]]
            label = f"{name} {kind.title()} unavailable"
            if kind == "ult" and s.energy[actor] < units[actor].max_energy:
                label += f" ({s.energy[actor]:.3f}/{units[actor].max_energy:g})"
    note = f"Route {settings['seed']} · {n} of {settings['commands']} commands · roll seed {seed}"
    extra = "Saved inputs and waits. Changing the seed rolls new targets."
    if settings.get("finish_assists"):
        extra += " This route lets each Assist finish before the next Ult."
    sample = settings.get("verification")
    if gear == settings["gear"] and sample and sample["count"]:
        extra += (f" Previously cleared {len(sample['wins']):,}/{sample['count']:,} "
                  "fresh seeds with these gloves.")
    return s, label, note, extra


def render(query):
    params = parse_qs(query, keep_blank_values=True, max_num_fields=6, strict_parsing=True)
    if any(k not in ("gear", "seed", "condition", "reset", "auto", "mode") or len(v) != 1
           for k, v in params.items()):
        raise ValueError("Unknown or duplicate replay parameter")
    args = {k: v[0] for k, v in params.items()}
    mode = args.get("mode", "video")
    default_seed = PLANS.get(mode, {"video": 52, "settle": 186}.get(mode, 1))
    seed = int(args.get("seed", default_seed))
    if not 0 <= seed <= 2147483647:
        raise ValueError("Use a seed from 0 to 2147483647")
    default_gear = "hands" if mode == "video" else "card"
    gear, condition, reset = (args.get("gear", default_gear), args.get("condition", "none"),
                              args.get("reset", "normal"))
    sel = dict(gear=_options(GEAR, gear), rolls=_options(ROLLS, condition), reset=_options(RESET, reset),
               mode=_options(MODES, mode))
    sim, title, result_note, scope = _run(mode, gear, seed, condition, reset == "carry")
    rows = sim.trace
    first = max(row["av"] for row in rows if row["wave"] == 1)
    second = f"{sim.av:.3f}" if sim.wave == 2 else "—"
    hit_names = escape(target_names(sim.hit_seq))
    wolves = ", ".join(NAMES[w] for w in sim.wolves) or "—"
    bounces = []
    for n, outcome in enumerate(sim.instants, 1):
        allies = [i for i in outcome if i >= 0]
        bounces.append(f"Aha {n} · {len(outcome)-len(allies)} enemy hits · allies {target_names(allies)}")
    comp = dict(mode=mode, seed=seed, gear="hands" if gear == "card" else "card",
                condition=condition, reset=reset)
    return PAGE.substitute(**sel, seed=seed, event_rows=_events(rows), title=escape(title),
                           status="win" if sim.victory else "stop", note=escape(result_note),
                           scope=escape(scope),
                           first=f"{first:.3f}", second=second, hits=hit_names, wolves=wolves,
                           bounces=escape("  /  ".join(bounces) or "No natural Aha turn reached"),
                           comparison=escape(urlencode(comp)), tingyun=f"{sim.units[3].panel_spd:.3f}",
                           show="checked" if args.get("auto") == "1" else "",
                           compare_text="Try combat gloves" if gear == "card" else "Try printed gloves")
