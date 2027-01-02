"""Unit tests for smart_director art-direction, anti-repetition, and brand compliance."""
import unittest

import director
import production_model as pm
import smart_director as sd


class TestSmartDirector(unittest.TestCase):
    def _sample_beats(self, n=10):
        roles = ["hook"] + ["develop"] * (n - 2) + ["close"]
        return [
            {
                "beat_index": i,
                "start": i * 2.5,
                "end": (i + 1) * 2.5,
                "dur": 2.5,
                "editorial_role": roles[i],
                "text_span": f"مشهد رقم {i} حول القراءة والتفكير العميق",
                "metaphor": "open_book",
                "collage": [{"id": "cutouts/open-book.png"}] if i % 3 == 0 else [],
            }
            for i in range(n)
        ]

    def test_zero_adjacent_repetition(self):
        beats = self._sample_beats(12)
        audit = sd.direct_beats(beats)
        self.assertTrue(audit["passed"], f"Expected clean audit, got: {audit['issues']}")
        self.assertEqual(audit["quality_score"], 100)
        self.assertGreaterEqual(audit["unique_layouts"], 4)
        self.assertGreaterEqual(audit["unique_polarities"], 3)
        for i in range(1, len(beats)):
            cur = beats[i]["art_direction"]
            prev = beats[i - 1]["art_direction"]
            for key in ("polarity", "layout", "transition", "camera_move"):
                self.assertNotEqual(cur[key], prev[key], f"Repeated {key} at beat {i}")

    def test_close_beat_never_uses_bright_accent_bg(self):
        beats = self._sample_beats(8)
        sd.direct_beats(beats)
        self.assertNotEqual(beats[-1]["art_direction"]["polarity"], "accent")

    def test_tokens_reference_official_brand_css_vars_only(self):
        for name, tokens in sd.POLARITY_TOKENS.items():
            for role, value in tokens.items():
                self.assertTrue(
                    value.startswith("var(--brand-"),
                    f"{name}.{role} must use brand CSS token, got {value}",
                )

    def test_deterministic_output(self):
        a = self._sample_beats(6)
        b = self._sample_beats(6)
        sd.direct_beats(a)
        sd.direct_beats(b)
        self.assertEqual(
            [x["art_direction"] for x in a],
            [x["art_direction"] for x in b],
        )

    def test_audit_detects_empty_and_long_beats(self):
        beats = [
            {"dur": 6.0, "text_span": "", "collage": [], "art_direction": {"polarity": "ink"}},
            {"dur": 0.4, "text_span": "قصير", "art_direction": {"polarity": "ink"}},
        ]
        audit = sd.audit_storyboard(beats)
        self.assertFalse(audit["passed"])
        self.assertLess(audit["quality_score"], 100)
        joined = "\n".join(audit["issues"])
        self.assertIn("long static beat", joined)
        self.assertIn("empty beat", joined)
        self.assertIn("repeated polarity", joined)

    def test_director_emits_art_direction_audit(self):
        import json
        from pathlib import Path
        cfg = json.loads(Path("configs/pro-reading.json").read_text(encoding="utf-8"))
        sb = director.plan_storyboard(cfg)
        self.assertIn("art_direction_audit", sb)
        self.assertGreaterEqual(sb["art_direction_audit"]["unique_layouts"], 2)
        self.assertGreaterEqual(sb["art_direction_audit"]["unique_polarities"], 2)
        self.assertTrue(all("art_direction" in b for b in sb["beats"]))
        # Verify zero consecutive duplicate polarity/layout/transition/camera_move
        for i in range(1, len(sb["beats"])):
            cur, prev = sb["beats"][i]["art_direction"], sb["beats"][i - 1]["art_direction"]
            for key in ("polarity", "layout", "transition", "camera_move"):
                self.assertNotEqual(cur[key], prev[key], f"Repeated {key} at beat {i}")
        project = pm.from_reel_config(cfg)
        self.assertEqual(pm.validate_project(project), [])


if __name__ == "__main__":
    unittest.main()
