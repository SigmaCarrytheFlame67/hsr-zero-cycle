"""Eidolon and light cone switches used by the account build (make_account.py)."""

import unittest

import catalog
import party_actions as pa
from encounter import Battle, read_build
from party_actions import A, P, S, Y
from make_account import rebase
from test_party_actions import Host


def host(eidolon=2, city=True, mushy=(0, 1, 1, 1)):
    h = Host.__new__(Host)
    h.eidolons = (eidolon, 0, 0, 0)
    h.sw_city = city
    h.yg_sig = h.pearl_sig = h.aha_sig = False
    h.mushy_wear = mushy
    pa.init(h)
    return h


class Account(unittest.TestCase):
    def test_build_file(self):
        b = rebase(read_build())
        self.assertEqual([u["cone"] for u in b["units"]][1:], [catalog.find("light_cones", "mushy")["name"]] * 3)
        self.assertEqual(b["units"][0]["speed"], 192)  # 173 + 18% of base 110
        self.assertEqual(b["units"][3]["speed"], 146)  # 160 minus Echo's 12 base SPD
        team = {"units": [dict(character=u["name"], eidolon=u["eidolon"], cone=u["cone"],
                               superimposition=u["superimposition"], cavern=u["cavern"],
                               planar=u["planar"]) for u in b["units"]]}
        self.assertEqual(catalog.coverage(team), [])

    def test_no_signature_energy_or_fortune(self):
        h, sig = host(), Host()
        self.assertAlmostEqual(sig.energy[Y] - h.energy[Y], 15)
        self.assertEqual(h.fortune, 0)

    def test_e2_initial_mmr_counts(self):
        h = host()
        h.mmr = 230
        h.energy = put4(h.energy, S, 999)
        h.mmr_before = h.mmr
        pa.ult(h, S, -1) if hasattr(pa, "ult") else pa.perform(h, (S, "ult", -1))
        e2 = [e for e in h.events if e[:1] == ("extra",) and e[-1] == "e2"]
        # 230 held + 20 from the Ult + 20 Punchline from Cosmic City = 270 → 2 turns
        self.assertEqual(len(e2), 2)
        self.assertEqual(h.god, 5)

    def test_e0_no_extra_turns(self):
        h = host(eidolon=0, city=False)
        h.mmr = 290
        pa.perform(h, (S, "ult", -1))
        self.assertFalse([e for e in h.events if e[:1] == ("extra",)])
        self.assertEqual(h.god, 3)

    def test_city_once_until_three_basics(self):
        gained = []
        for city in (False, True):
            h = host(eidolon=0, city=city)
            h.mmr = 60
            before = h.punchline_total
            pa.perform(h, (S, "ult", -1))
            gained.append(h.punchline_total - before)
        self.assertEqual(gained[1] - gained[0], 20)
        self.assertFalse(h.city_ready)
        for _ in range(3):
            pa.perform(h, (S, "eba", -1))
        self.assertTrue(h.city_ready)

    def test_e1_keeps_a_fifth(self):
        kept = []
        for e in (0, 1):
            h = host(eidolon=e, city=False)
            h.mmr = 200
            pa.perform(h, (S, "ult", -1))
            for _ in range(3):
                pa.perform(h, (S, "eba", -1))
            self.assertEqual(h.god, 0)
            kept.append(h.mmr)
        self.assertEqual(kept[0], 0)
        self.assertTrue(0 < kept[1] <= 0.2 * 420)

    def test_battle_reads_switches(self):
        b = Battle(rebase(read_build()), 1, speed="mid")
        self.assertEqual(b.eidolons[0], 2)
        self.assertTrue(b.sw_city)
        self.assertFalse(b.yg_sig or b.pearl_sig or b.aha_sig)
        self.assertEqual(b.sw_luck, 0.0)


def put4(t, i, v):
    return tuple(v if k == i else x for k, x in enumerate(t))


if __name__ == "__main__":
    unittest.main()
