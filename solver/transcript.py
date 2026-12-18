"""Exact Evanescia resource transcript of 小风-QAQ's 0-AV King Pom-Pom clear (BV1ThsT6aE5P).

No value is fitted to the HUD. Every gain is a kit/script amount:
  ERR 1.4023940078 (L15 ERR rope + S1 signature, from RelicMainAffixConfig / EquipmentSkillConfig)
  Energy <-> CB sync capped at 100 per instance; Fox every 240 actual Energy gained, +10 base back
  Ult: -240, +5 base, then the Aha-E2 overflow bank (<=240) is refunded (no CB sync, counts for Fox)
  Kill: +10 base to the killer. Evanescia kills both phase-1 adds and Fire/Quantum/Imaginary in phase 2.
Resource model after the other assistant's fox.py (repo main, results/pom-pom), with kills placed at
their filmed times. The video's Fox % readings are printed beside the prediction as checks only.
"""
from decimal import Decimal as D
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent / "data" / "ledger"
num = lambda o: D(str(o["Value"]))
rope = next(x for x in json.loads((HERE / "RelicMainAffixConfig.json").read_text())
            if x["GroupID"] == 56 and x["Property"] == "SPRatioBase")
lc = next(x for x in json.loads((HERE / "EquipmentSkillConfig.json").read_text())
          if x["SkillID"] == 23058 and x["Level"] == 1)
p = list(map(num, lc["ParamList"]))
R = 1 + num(rope["BaseValue"]) + 15 * num(rope["LevelAdd"]) + p[3] + min(480 - p[4], p[6]) // 10 * p[5]


class Eva:
    def __init__(s):
        s.e = s.f = s.cb = D(240)              # script: starts with 240 Energy and CB to match
        s.bank = s.pt = D(0)
        s.up = s.boost = False
        s.ults = 0

    def _pt(s, q):
        s.cb += q
        if s.up:
            s.pt += q
            if s.pt >= 480:
                s.boost, s.pt = True, s.pt % 480

    def gain(s, q, kind="base"):
        q = D(q)
        if kind == "cb":
            s._pt(q)
            q = min(q, 100)
        if kind in ("cb", "base"):
            q *= R
        real = min(480 - s.e, q)
        s.e += real
        if kind != "refund" and s.up:
            s.bank = min(240, s.bank + q - real)
        s.f += min(240, real)
        if kind in ("base", "break"):
            s._pt(real)

    def echo(s, x): s.gain(x, "cb")
    def elation_skill(s): s.gain(5); s.echo(15)
    def settle(s, x):                          # Instant: own CB + transfers from YG, Pearl, Aha (half)
        s.echo(x)
        for _ in range(3):
            s.echo(D(x) // 2)
    def fox(s):
        assert s.f >= 240, "Master Fox not charged"
        s.f -= 240; s.gain(10)
    def ult(s):
        assert s.e >= 240, "Ult not affordable"
        boosted, s.boost = s.boost, False
        s.e -= 240; s.gain(5)
        back, s.bank = s.bank, D(0)
        s.gain(back, "refund")
        s.ults += 1
        s.last_boost = boosted
        return boosted, back
    def refill(s): s.gain(480 - s.e, "break")   # Ruinous Embers


ROWS = []
def row(t, action, s, video=None, note=""):
    if action.startswith("Evanescia Ult") and getattr(s, "last_boost", False):
        action += " [x2.5: 480 Party Trick boost]"
        s.last_boost = False
    ROWS.append((t, action, float(s.e), float(s.f / D("2.4")), video, float(s.bank), float(s.cb), float(s.pt), note))

def run():
    s = Eva()
    s.gain(20); s.echo(20); s.echo(10)
    row("0:10", "Battle entry: Evanescia's attack (+20), Technique (20 CB), Pearl Technique (10 CB)", s, 129)
    s.fox();               row("0:14", "Master Fox follow-up", s, 35)
    s.elation_skill(); s.settle(20); s.elation_skill()
    row("0:24", "Aha Technique Instant (20) + E1 Elation Skill", s, 88)
    row("0:27", "Boss single-target hit on Yao Guang; Steam Wash (2 Antibac)", s)
    b, _ = s.ult();        row("0:30", "Evanescia Ult 1", s, 91)
    s.echo(10); s.echo(15); s.echo("7.5")
    row("0:35-0:43", "Pearl Ult -> Yao Guang; YG extra-turn Basic (transfers, temp CB expiry)", s, 110)
    s.fox();               row("0:44", "Master Fox", s, 16)
    s.elation_skill();     row("0:45-0:47", "E1 Elation Skill; Fire field down; Pommy Enhanced Basic", s)
    s.elation_skill();     row("0:49", "Yao Guang Ult -> Instant (40) Elation Skill", s, 39)
    s.settle(40); s.up = True
    row("1:05", "Instant settles; Aha Ult 1 (Path ascends, Aha E2 bank opens)", s, 97)
    s.gain(10)
    row("1:05-1:10", "Aha's Ult kills the Fire add (no Energy for Eva); Evanescia's follow-up kills the Quantum add "
        "(immune to Aha's Quantum) +10 base; Pommy x2; Steam Wash ends 1,935,799", s)
    b, back = s.ult();     row("1:12", f"Evanescia Ult 2 (bank refund {back:.3f})", s)
    s.fox();               row("1:17", "Master Fox (its E1 Elation Skill is deferred to 1:47)", s, 12)
    b, back = s.ult();     row("1:18", "Evanescia Ult 3", s)
    s.refill();            row("1:23-1:25", "Pommy breaks the boss -> Ruinous Embers (all Ults ready)", s)
    s.fox(); s.elation_skill(); row("1:27-1:29", "Master Fox + E1 Elation Skill", s, 15)
    b, back = s.ult();     row("1:31", f"Evanescia Ult 4, bank refund {back:.3f}; boss 63% -> 5%", s, 35, "displayed 11,115,260")
    row("1:36", "Aha Ult 2 finishes phase 1", s)
    s.gain(5);             row("1:47", "Evanescia Elation Skill (Fox 3's deferred E1): +5 base", s, 38)
    s.echo(15);            row("1:47", "  ... its 15 CB", s)
    s.gain(10); s.gain(10); s.gain(10)
    row("1:49-1:55", "Three enemy actions hit the team: enemy Pommy and the boss twice (+10 base each)", s, None,
        "3rd hit is the one unconfirmed event")
    s.echo("2.5");           row("1:56", "Playable Aha Skill on Evanescia (pool 103 kept)", s, 65)
    s.echo("2.5"); s.gain(30); row("2:01", "Evanescia natural Skill (4 Eagle advances)", s)
    s.echo(10);              row("2:04-2:08", "Yao Guang Ult; Pearl Ult -> Evanescia", s)
    s.elation_skill();     row("2:18", "Instant (40) Elation Skill", s, 102)
    s.settle(40);          row("2:21", "Instant settles", s)
    s.fox();               row("2:22", "Master Fox", s)
    s.echo(30); s.gain(30); s.cb -= 27
    row("2:22-2:25", "Evanescia extra-turn Skill (Pearl); 3 fields fall 2:28-2:31", s)
    s.elation_skill();     row("2:26", "E1 Elation Skill", s)
    b, back = s.ult();     row("2:34", f"Evanescia Ult 1 (bank refund {back:.3f})", s)
    s.fox();               row("2:41", "Master Fox; Pommy", s)
    s.elation_skill();     row("2:43", "Evanescia Elation Skill; Pommy 2:45", s)
    b, back = s.ult();     row("2:47", f"Evanescia Ult 2, Steam Wash ends 2,322,959 (bank refund {back:.3f})", s)
    s.gain(10); s.gain(10); s.gain(10)
    row("2:49-2:52", "Evanescia kills Quantum (2:49), Fire, Imaginary (+10 base each); Pommy", s, 54)
    b, back = s.ult();     row("2:54", "Evanescia Ult 3", s, None, "displayed 1,767,749 near 2:58")
    s.echo("2.5"); s.gain(30); row("3:01", "Evanescia natural Skill (Pearl 30% + 3 Eagle advances)", s)
    s.refill();            row("3:03-3:04", "Pommy breaks the boss -> Ruinous Embers", s)
    b, back = s.ult();     row("3:09", f"Evanescia Ult 4: 58% -> 0, clear", s)
    return s

if __name__ == "__main__":
    s = run()
    print(f"ERR {R}  Ults cast: {s.ults}/8")
    for t, a, e, fp, v, bank, cb, pt, note in ROWS:
        print(f"{t:10} {e:9.3f}  Fox {fp:7.2f}%  video {'' if v is None else v:>4}  bank {bank:8.3f}  CB {cb:8.2f}  PT {pt:7.2f}  {a} {note}")


def markdown():
    ROWS.clear()
    s = run()
    out = ["# King Pom-Pom 0-AV clear: exact Evanescia resource transcript", "",
           "Generated by `python transcript.py --md` from kit and script amounts only. **No value is fitted to the video.**",
           "The video's Master Fox % readings are listed only as checks.", "",
           f"ERR {R} · Ults cast {s.ults}/8 · ✓ = prediction within 1.5 points of the reading", "",
           "| Time | Action | Energy | Fox % | Video | Overflow bank | CB | Party Trick | Note |",
           "|---|---|---:|---:|---:|---:|---:|---:|---|"]
    for t, a, e, fp, v, bank, cb, pt, note in ROWS:
        chk = "" if v is None else f"{v} {'✓' if abs(fp - v) <= 1.5 else '✗'}"
        out.append(f"| {t} | {a} | {e:.3f} | {fp:.2f} | {chk} | {bank:.3f} | {cb:.2f} | {pt:.2f} | {note} |")
    return "\n".join(out) + "\n"

if __name__ == "__main__" and "--md" in __import__("sys").argv:
    Path(__file__).with_name("POMPOM_TRANSCRIPT.md").write_text(markdown(), encoding="utf-8")
