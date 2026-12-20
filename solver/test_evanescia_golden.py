"""Compare one fully specified roll assignment and a real seeded replay."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import replay_showcase as ref
from tools.fox_audit import Ledger


def run_golden(seed=None, verbose=True):
    run = ref.replay(seed=seed)
    if verbose:
        print(*run.timeline, sep="\n")
    if not run.cleared or run.av or run.wiped:
        raise AssertionError(run.timeline[-3:])
    return run


class RecordedRoute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_record = run_golden(verbose=False)
        cls.checks = ref.compare(cls.run_record)
        cls.a = {r["event"]: r for r in cls.run_record.actions}

    def test_event_order_and_damage(self):
        # compare() checks phase and every mapped event against the TSV.
        self.assertEqual(len(self.checks), 59)
        misses = {r["event"]: r["difference"] for r in self.checks if r["difference"]}
        self.assertEqual(misses, {"basic_Yao_1": -1, "fox_7": 1, "ult_Eva_8": 1})
        run = self.run_record
        self.assertEqual((len(run.actions), len(run.decisions)), (81, 33))
        self.assertEqual((run.av, run.sp, run.points, run.boss_hp), (0, 3, 229, 0))
        self.assertEqual(sum(k.startswith("ult_") for k in self.a), 14)
        self.assertEqual(sum(k.startswith("e1_") for k in self.a), 6)
        self.assertEqual(sum(k.startswith("fox_") for k in self.a), 7)

    def test_instants_settle_before_fox(self):
        self.assertEqual([self.a[f"payout_{n}"]["pl"] for n in (1, 2, 3)], [11, 53, 157])
        self.assertGreater(self.a["instant_Eva_3"]["fox_pct"], 100)
        self.assertLess(self.a["fox_5"]["fox_pct"], 16)
        self.assertEqual([self.a[key]["pl"] for key in
                          ("fox_5", "extra_Eva_1", "skill_Eva_2", "extra_end_Eva_1")],
                         [157, 217, 227, 179])

    def test_yao_has_the_turn_before_either_pending_ability(self):
        a = self.a
        self.assertEqual((a["extra_Yao_1"]["pending_abilities"], a["extra_Yao_1"]["pending_actions"]),
                         ("aha_crit fox", "pommy"))
        self.assertEqual([a[k]["pl"] for k in ("ult_Pearl_1", "extra_Yao_1", "basic_Yao_1",
                                               "extra_end_Yao_1", "aha_crit_1")], [31, 91, 94, 34, 34])
        self.assertEqual(a["basic_Yao_1"]["yao_cb"], 45)
        self.assertEqual(a["aha_crit_1"]["wish"], 7)
        boon = [h for h in self.run_record.packets if h["event"] == "basic_Yao_1" and h["kind"] == "elation"]
        self.assertEqual([(h["target"], int(h["damage"])) for h in boon], [("Fire", 6082)])

    def test_kills_are_distinct_from_refills(self):
        self.assertEqual(self.run_record.refills, [
            ("ult_Aha_1", "Fire", 2516540), ("e1_6", "Quantum", 2129380),
            ("ult_Eva_6", "Physical", 2516540)])
        self.assertEqual(self.run_record.kills, [
            ("ult_Aha_1", "Physical"), ("ult_Eva_2", "Fire"),
            ("fox_6", "Imaginary"), ("fox_6", "Fire"), ("ult_Eva_6", "Quantum"),
            ("ult_Eva_7", "Physical"), ("ult_Eva_8", "King Pom-Pom")])
        last = [h for h in self.run_record.packets if h["event"] == "ult_Aha_2"]
        self.assertEqual(len(last), 6)  # primary + all five bounces on a lethal attack

    def test_pommy_breaks_both_bars(self):
        self.assertEqual([self.a[f"pommy_{i}"]["toughness"] for i in range(1, 11)],
                         [360, 170, 0, 740, 640, 510, 390, 260, 110, 0])
        for i in [3, 10]:
            self.assertTrue(self.a[f"pommy_{i}"]["ready"])
            self.assertEqual(self.a[f"pommy_{i}"]["energy"], 480)

    def test_eight_ultimates(self):
        ults = [self.a[f"ult_Eva_{i}"] for i in range(1, 9)]
        self.assertEqual([a["effective_cb"] for a in ults], [480, 603, 639, 1103, 1370, 1392, 1413, 1798])
        self.assertEqual([a["boost"] for a in ults], [1, 1, 1, 2.5, 1, 1, 1, 2.5])
        self.assertEqual([round(a["refund"], 2) for a in ults], [0, 0, 0, 42.07, 236.21, 73.34, 0, 14.02])

    def test_against_independent_decimal_ledger(self):
        by_time = {r.time: r for r in Ledger().run()}
        labels = {"0:10": "entry_1", "0:14": "fox_1", "0:24": "e1_1", "0:27": "shears_1",
                  "0:30": "ult_Eva_1", "0:40": "extra_Yao_1", "0:43": "extra_end_Yao_1",
                  "0:45": "fox_2", "0:53": "e1_2", "1:04": "instant_Eva_2", "1:05": "payout_2",
                  "1:10": "pommy_2", "1:12": "ult_Eva_2", "1:17": "fox_3", "1:18": "ult_Eva_3",
                  "1:25": "pommy_3", "1:27": "fox_4", "1:29": "e1_3", "1:31": "ult_Eva_4",
                  "1:48": "e1_4", "1:49": "soap_1", "1:55": "cleanse_1", "1:56": "start_Aha_1",
                  "2:01": "skill_Eva_1", "2:08": "ult_Pearl_2", "2:18": "instant_Eva_3",
                  "2:21": "payout_3", "2:22": "fox_5", "2:25": "extra_end_Eva_1", "2:26": "e1_5",
                  "2:38": "ult_Eva_5", "2:40": "fox_6", "2:43": "e1_6", "2:52": "ult_Eva_6",
                  "2:58": "ult_Eva_7", "3:01": "skill_Eva_3", "3:04": "pommy_10",
                  "3:08": "fox_7", "3:17": "ult_Eva_8"}
        for time, event in labels.items():
            r = by_time[time]
            for name, value in (("energy", r.energy), ("fox", r.fox), ("pt", r.pt),
                                ("cb", r.cb_flow), ("overflow", r.bank)):
                with self.subTest(time=time, field=name):
                    self.assertAlmostEqual(self.a[event][name], float(value), places=6)

    def test_natural_seed_and_invalid_inputs(self):
        natural = run_golden(seed=66, verbose=False)
        self.assertIsNone(natural.witness)
        self.assertFalse(natural.forced_hits)
        self.assertEqual(natural.hit_seq, [1])
        self.assertFalse(ref.replay(seed=0, inputs=()).cleared)
        with self.assertRaises(ref.Divergence):
            ref.replay(rolls={})
        with self.assertRaises(ref.Divergence):
            ref.replay(rolls={**ref.WITNESS, "entry_1": ref.Rolls("", "F")})
        with self.assertRaises(ref.Divergence):
            ref.replay(inputs=ref.INPUTS + (ref.AHA,))


if __name__ == "__main__":
    unittest.main()
