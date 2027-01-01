import unittest
import numpy as np
import qc


class GateTests(unittest.TestCase):
    def test_late_freeze_and_blank_excluding_intentional_end_card(self):
        f = np.random.default_rng(5).integers(0, 255, (25, 16, 16), dtype=np.uint8)
        f[20:] = 0
        self.assertFalse(qc.release_blockers(qc.production_checks(f, {"endT": 4})))
        f[8:16] = f[7]
        f[17] = 0
        self.assertEqual(qc.release_blockers(qc.production_checks(f, {"endT": 4})),
                         ["blank frame samples", "frozen intervals"])

    def test_repeated_direction_and_visible_invented_number(self):
        beat = {"art_direction":{"transition":"iris"}}
        cfg = {"_v4_storyboard":{"beats":[beat, beat]}, "scenes":[{"narr":"اقرأ ٥ دقائق"}]}
        layout = {"samples":[{"boxes":[{"text":"اقرأ ٥٠ دقيقة"}]}]}
        checks = qc.production_checks(np.arange(256).reshape(1,16,16), cfg, layout)
        self.assertEqual(qc.release_blockers(checks),
                         ["adjacent direction repeats", "unsupported on-screen quantities"])
        self.assertFalse(qc.release_blockers([("hero pixel detail","WARN","low")]))
