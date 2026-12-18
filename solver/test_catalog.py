"""The catalog reads the pinned data faithfully and refuses unmodeled setups."""

import unittest

import catalog
from encounter import read_build


def showcase_team():
    units = read_build()["units"]
    return {"units": [dict(character=u["name"], eidolon=u["eidolon"], cone=u["cone"],
                           superimposition=u["superimposition"], cavern=u["cavern"],
                           planar=u["planar"]) for u in units]}


class Catalog(unittest.TestCase):
    def test_data_unchanged(self):
        self.assertEqual(catalog.verify(), [])

    def test_registry_names_exist(self):
        for kind, names in (("characters", catalog.MODELED["characters"]),
                            ("light_cones", catalog.MODELED["light_cones"]),
                            ("relic_sets", catalog.MODELED["relic_sets"])):
            for name in names:
                self.assertEqual(catalog.find(kind, name)["name"], name)

    def test_cone_superimposition(self):
        s1 = catalog.light_cone("Welcome to the Cosmic City", 1)
        s5 = catalog.light_cone("23057", 5)
        self.assertEqual(s1["flat_stats"], {"SpeedAddedRatio": 0.18})
        self.assertEqual(s5["params"], [0.3, 0.36, 40, 3])
        self.assertIn("SPD by 18%", s1["text"])
        self.assertAlmostEqual(s1["base_stats"]["atk"], 476.28)

    def test_eidolon_text_and_skill_levels(self):
        e0 = catalog.character("Silver Wolf LV.999", 0)
        e5 = catalog.character("silver wolf lv 999", 5)
        self.assertFalse(e0["eidolons"][1]["active"])
        self.assertIn("120 point(s)", e0["eidolons"][1]["text"])
        lv = {s["id"]: s["level"] for s in e0["skills"]}
        lv5 = {s["id"]: s["level"] for s in e5["skills"]}
        self.assertEqual(lv["150601"], 6)
        self.assertEqual(lv["150603"], 10)
        self.assertEqual(lv5["150603"], 12)  # E5 raises the Ultimate by 2
        self.assertEqual(e0["base_stats"]["spd"], 110)

    def test_ambiguous_and_missing(self):
        with self.assertRaises(KeyError):
            catalog.find("characters", "no such unit")
        with self.assertRaises(KeyError):
            catalog.find("light_cones", "the")

    def test_showcase_fully_modeled(self):
        self.assertEqual(catalog.coverage(showcase_team()), [])

    def test_unmodeled_setup_is_listed(self):
        team = showcase_team()
        team["units"][0].update(eidolon=4, cone="Welcome to the Cosmic City", superimposition=2)
        gaps = catalog.coverage(team)
        self.assertFalse(any("E2" in g for g in gaps))
        self.assertTrue(any("E3" in g for g in gaps))
        self.assertTrue(any("E4" in g for g in gaps))
        self.assertTrue(any("Cosmic City S2" in g for g in gaps))


if __name__ == "__main__":
    unittest.main()
