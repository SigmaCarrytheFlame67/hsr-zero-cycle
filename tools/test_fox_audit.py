"""Run python -m unittest discover -s tools -p test_fox_audit.py."""
import csv
import io
import subprocess
import sys
import unittest
from decimal import Decimal as D
from pathlib import Path

if __package__:
    from . import fox_audit as audit
else:
    import fox_audit as audit


def rows(name="reference"):
    return {r.time: r for r in audit.Ledger(audit.VARIANTS[name]).run()}


class MechanicsTests(unittest.TestCase):
    def test_entry_no_direct_initiating_energy(self):
        self.assertEqual(audit.ERR, D("1.4023940078"))
        entry = rows()["0:10"]
        self.assertEqual(entry.cb_flow, 240 + 20 + 10 + 20)
        self.assertEqual(entry.energy, 240 + 50 * audit.ERR)
        self.assertEqual(entry.fox, entry.energy)

    def test_sync_does_not_feed_back(self):
        ledger = audit.Ledger()
        ledger.gain(120, "cb")
        self.assertEqual(ledger.cb_flow, 360)
        self.assertEqual(ledger.energy, 240 + 100 * audit.ERR)
        ledger.gain(5)
        self.assertEqual(ledger.cb_flow, 360 + 5 * audit.ERR)
        self.assertEqual(ledger.fox, 240 + 105 * audit.ERR)

    def test_one_break_packet_caps_fox_gain_only(self):
        ledger = audit.Ledger()
        ledger.energy = D(0)
        ledger.ascended = True
        ledger.gain(480, "break")
        self.assertEqual(ledger.energy, 480)
        self.assertEqual(ledger.fox, 240 + 240)
        self.assertEqual(ledger.cb_flow, 240 + 480)
        self.assertEqual(ledger.pt, 0)
        self.assertTrue(ledger.queued)

    def test_refund_credits_fox_and_rebanks_excess_without_cb(self):
        ledger = audit.Ledger()
        ledger.ascended = True
        ledger.energy = D(480)
        ledger.bank = D(240)
        ledger.ult("test", "U", kills=1)
        self.assertEqual(ledger.energy, 480)
        self.assertEqual(ledger.fox, 480)
        self.assertEqual(ledger.bank, 15 * audit.ERR)
        self.assertEqual(ledger.pt, 15 * audit.ERR)
        self.assertEqual(ledger.cb_flow, 240 + 15 * audit.ERR)

    def test_block_uses_attack_and_defense(self):
        self.assertEqual(audit.ATK, D("662.784912"))
        loss = audit.incoming("single", 1111) * D("0.4")
        self.assertEqual(round(loss, 3), D("356.947"))
        # Four independent predictions, before any display rounding.
        swings = [sum(audit.incoming(a, d) for a in ("aoe1", "aoe2")) * D("0.4")
                  for d in audit.PANEL_DEF]
        self.assertEqual([round(x, 3) for x in swings],
                         list(map(D, ("722.885", "696.046", "746.285", "386.762"))))
        ledger = audit.Ledger()
        ledger.shield("single", [1111])
        self.assertAlmostEqual(ledger.cb_flow - 240, loss * D("1.5") / 200 / 2)

    def test_spending_requires_the_resource(self):
        ledger = audit.Ledger()
        ledger.fox = ledger.energy = D("239.999")
        with self.assertRaisesRegex(audit.Unavailable, "Fox short"):
            ledger.spend_fox("test")
        with self.assertRaisesRegex(audit.Unavailable, "U short"):
            ledger.ult("test", "U")


class TranscriptTests(unittest.TestCase):
    def test_pearl_extra_turns_contribute_differently(self):
        r = rows()
        self.assertAlmostEqual(r["0:40"].energy - r["0:30"].energy, 25 * audit.ERR)
        self.assertAlmostEqual(r["0:43"].energy - r["0:40"].energy, D("7.5") * audit.ERR)
        # Eva receives the whole temporary grant. Removal affects CB only.
        self.assertEqual(r["2:25"].pt - r["2:22"].pt, 30)
        self.assertEqual(r["2:25"].cb_flow - r["2:22"].cb_flow, 6)
        self.assertAlmostEqual(r["2:25"].bank - r["2:22"].bank, 60 * audit.ERR)

    def test_aha_ult_does_not_duplicate_the_instant(self):
        r = rows()
        self.assertEqual(r["1:05"].cb_flow - r["1:04"].cb_flow, 40 + 3 * 20)
        self.assertAlmostEqual(r["1:05"].energy - r["1:04"].energy, 100 * audit.ERR)
        self.assertEqual(r["1:10"].energy, r["1:05"].energy)
        self.assertEqual(r["1:10"].bank, 0)
        self.assertGreater(rows("double-count-aha")["1:10"].bank, 100)

    def test_five_kill_credits_do_not_prove_kill_ownership(self):
        r, early, both = rows(), rows("p1-early-kill"), rows("p2-two-on-u1")
        self.assertGreater(early["1:10"].bank, 0)
        self.assertAlmostEqual(early["1:17"].fox, r["1:17"].fox)
        self.assertNotEqual(early["1:17"].pt, r["1:17"].pt)
        self.assertAlmostEqual(both["2:52"].fox, r["2:52"].fox)
        for variant in ("p1-no-kill", "p2-one-fox-kill", "p2-no-u2-kill", "one-hit-credit"):
            with self.subTest(variant=variant):
                delta = r["2:52"].fox - rows(variant)["2:52"].fox
                self.assertAlmostEqual(delta, 10 * audit.ERR)

    def test_checkpoint_regression_and_turn_boundary(self):
        r = rows()
        # Golden predictions from the source arithmetic, independent of HUD integers.
        for t, expected in (("1:17", "12.60208"), ("1:47", "38.89697"),
                            ("1:55", "64.94055"), ("1:56", "66.40138"),
                            ("2:18", "102.92205"), ("2:52", "54.84807")):
            with self.subTest(time=t):
                self.assertEqual(round(r[t].percent, 5), D(expected))
        self.assertAlmostEqual(r["1:56"].fox - r["1:55"].fox, D("2.5") * audit.ERR)
        no_rebank = rows("no-rebank")["2:52"].percent
        self.assertEqual(round(no_rebank, 5), D("53.50524"))
        # No new overflow from the two kills before U1's refund, since
        # both now follow U1. The undivided bank is still needed.
        self.assertLess(no_rebank, r["2:52"].percent)
        self.assertGreater(rows("p2-split")["2:38"].bank, r["2:38"].bank)

    def test_king_kill_and_fixed_refund(self):
        r = rows()
        final = r["3:17"]
        self.assertAlmostEqual(final.fox - r["3:08"].fox, 25 * audit.ERR)
        self.assertEqual(int(final.percent), 97)

    def test_shifted_hit_changes_only_the_intermediate_reading(self):
        r, shifted = rows(), rows("late-hit-credit")
        self.assertAlmostEqual(r["1:56"].fox - shifted["1:56"].fox, 10 * audit.ERR)
        for time in ("2:18", "2:52", "3:17"):
            self.assertAlmostEqual(shifted[time].fox, r[time].fox)

    def test_all_casts_feasible_and_boosts_conditional_on_breaks(self):
        events = audit.Ledger().run()
        self.assertEqual(sum(r.event == "Fox" for r in events), 7)
        self.assertEqual(sum(r.event.startswith(("P1 U", "P2 U")) for r in events), 8)
        self.assertEqual([r.event for r in events if r.boosted_cast], ["P1 U4", "P2 U4"])
        self.assertEqual([r.event for r in events if r.queued and "break" in r.event],
                         ["P1 break", "P2 break"])
        self.assertFalse(rows("p1-early-kill")["1:25"].queued)
        for r in events:
            self.assertTrue(0 <= r.energy <= 480 and 0 <= r.bank <= 240)
            self.assertTrue(r.fox >= 0 and 0 <= r.pt < 480)

    def test_variants_stop_at_the_first_infeasible_action(self):
        stops = {"aha-no-e2": "2:40 Fox", "aha-unmarked": "1:17 Fox"}
        for name, case in audit.VARIANTS.items():
            with self.subTest(name=name):
                if name in stops:
                    with self.assertRaisesRegex(audit.Unavailable, stops[name]):
                        audit.Ledger(case).run()
                else:
                    self.assertEqual(audit.Ledger(case).run()[-1].time, "3:17")

    def test_csv_runs_from_another_directory(self):
        out = subprocess.check_output([sys.executable, str(Path(audit.__file__).resolve()), "--csv"],
                                      cwd=Path(__file__).resolve().parent, text=True)
        records = list(csv.DictReader(io.StringIO(out)))
        self.assertEqual(len(records), len(audit.Ledger().run()))
        self.assertEqual(records[-1]["boost_used"], "1")
        self.assertEqual(D(records[-1]["energy"]), rows()["3:17"].energy)


if __name__ == "__main__":
    unittest.main()
