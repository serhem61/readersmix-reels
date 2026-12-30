#!/usr/bin/env python3
"""Unit tests for clone voice_style resolution and excited punctuation shaping."""
import unittest

import clone_tts


class TestVoiceStyle(unittest.TestCase):
    def test_resolve_style_defaults_to_excited_for_clone(self):
        name, st = clone_tts.resolve_style({"voice_tts": "clone"})
        self.assertEqual(name, "excited")
        self.assertFalse(st["ultimate"])
        self.assertTrue(st["shape"])
        self.assertIn("Excited", st["control"])

    def test_resolve_style_from_voice_tts_dict_and_aliases(self):
        name, st = clone_tts.resolve_style({"voice_tts": {"voice": "clone", "style": "هادئ"}})
        self.assertEqual(name, "calm")
        self.assertFalse(st["ultimate"])
        name, st = clone_tts.resolve_style({"voice_tts": "clone", "voice_style": "neutral"})
        self.assertEqual(name, "neutral")
        self.assertTrue(st["ultimate"])
        self.assertEqual(st["control"], "")
        self.assertIsNone(st["fx"])

    def test_resolve_style_overrides_and_unknown(self):
        name, st = clone_tts.resolve_style({
            "voice_tts": "clone",
            "voice_style": "not-a-style",
            "voice_control": "Warm radio host",
            "voice_cfg": 9,
        })
        self.assertEqual(name, "excited")
        self.assertEqual(st["control"], "Warm radio host")
        self.assertFalse(st["ultimate"])
        self.assertEqual(st["cfg"], 3.0)

    def test_shape_excited_text(self):
        self.assertEqual(clone_tts.shape_excited_text(""), "")
        self.assertEqual(clone_tts.shape_excited_text("هل تعرف السبب؟"), "هل تعرف السبب؟")
        self.assertEqual(clone_tts.shape_excited_text("ابدأ الآن."), "ابدأ الآن!")
        self.assertEqual(clone_tts.shape_excited_text("تابعنا"), "تابعنا!")
        shaped = clone_tts.shape_excited_text(
            "السبب بسيط، أنت تبدأ بخطوات كبيرة جدًا اليوم."
        )
        self.assertIn("!", shaped)
        self.assertNotIn("،", shaped)
        self.assertTrue(shaped.endswith("!"))

    def test_rubberband_fallback_chains(self):
        fx = clone_tts.STYLES["excited"]["fx"]
        chains = clone_tts._rubberband_fallback_chains(fx)
        self.assertGreaterEqual(len(chains), 2)
        self.assertTrue(any("asetrate=" in c and "atempo=" in c for c in chains))
        self.assertTrue(any(c.startswith("atempo=") for c in chains))
        self.assertTrue(all("rubberband" not in c for c in chains))


if __name__ == "__main__":
    unittest.main(verbosity=2)
