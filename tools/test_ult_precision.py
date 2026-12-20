"""Run python -m unittest discover -s tools -p test_ult_precision.py."""
from dataclasses import replace
from math import floor, fsum
import struct
import unittest
from unittest.mock import patch

if __package__:
    from . import ult_precision as audit
else:
    import ult_precision as audit


def single(x):
    return struct.unpack("!f", struct.pack("!f", x))[0]


class PrecisionTests(unittest.TestCase):
    def test_round_after_each_operation(self):
        a, b = audit.Arithmetic(32), audit.Arithmetic(64)
        self.assertEqual(a.add(2**24, 1, -(2**24)), 0)
        self.assertEqual(b.add(2**24, 1, -(2**24)), 1)
        self.assertEqual(a.mul(.2, .4, 1.4), single(single(single(.2) * single(.4)) * single(1.4)))
        self.assertEqual(a.div(1, 3), single(1 / 3))
        with self.assertRaises(ValueError):
            audit.Arithmetic(16)

    def test_panel_and_routing_are_independent_of_hud(self):
        with patch.object(audit, "observed", side_effect=AssertionError("read HUD")):
            self.assertAlmostEqual(audit.panel_attack(), 3206.52419529, places=8)
            for cast in audit.CASTS:
                count = len(cast.targets)
                self.assertEqual(len(cast.bounces), 9 if count == 1 else 7 if count == 2 else 6)
                self.assertTrue(set(cast.bounces) <= set(cast.targets))
                self.assertIn(cast.boon, (*cast.targets, None))
                hits = audit.predict(cast, 64).packets
                self.assertEqual(len(hits), 2 * (count + len(cast.bounces)) + int(cast.boon is not None))
                self.assertEqual(sum(x > 0 for x in hits), 4 if cast.first else len(hits))

    def test_floor_boost_and_boon(self):
        first, boosted, last = audit.CASTS[0], audit.CASTS[3], audit.CASTS[7]
        self.assertEqual((first.held, first.points), (406, 480))
        self.assertEqual(audit.predict(first, 32), audit.predict(replace(first, held=480), 32))
        actual = audit.predict(boosted, 64).packets
        plain = audit.predict(replace(boosted, party_trick=False), 64).packets
        for x, y in zip(actual[:-1], plain[:-1], strict=True):
            self.assertAlmostEqual(x, 2.5 * y)
        self.assertEqual(actual[-1], plain[-1])
        self.assertIsNone(last.boon)
        self.assertEqual(len(audit.predict(last, 64).packets), 20)

    def test_counter_rounding(self):
        for cast in audit.CASTS:
            result = audit.predict(cast, 32)
            manual = 0
            for hit in result.packets:
                self.assertEqual(single(hit), hit)
                manual = single(manual + hit)
            self.assertEqual(manual, result.total)
        self.assertEqual(fsum(result.packets), 12973439.265625)
        self.assertEqual(result.accumulation_error, .734375)

    def test_hud_comparison_keeps_the_misses(self):
        def differences(bits):
            return tuple(floor(audit.predict(c, bits).total) - hud
                         for c, hud in zip(audit.CASTS, audit.observed(), strict=True))
        self.assertEqual(differences(64), (0, 0, 0, 0, 0, 0, 0, 1))
        self.assertEqual(differences(32), (0, 0, 1, 2, 0, 0, 0, 5))


if __name__ == "__main__":
    unittest.main()
