#!/usr/bin/env python3
"""Fallback test: if clone_tts raises, synthesize_scenes must keep going with edge-tts."""
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import clone_tts
import tts


class TestCloneFallback(unittest.TestCase):
    def test_parse_accepts_clone_string_and_dict(self):
        self.assertEqual(tts._parse_tts_cfg({"voice_tts": "clone"})["voice"], "clone")
        self.assertEqual(tts._parse_tts_cfg({"voice_tts": {"voice": "clone"}})["voice"], "clone")
        self.assertTrue(clone_tts.is_clone_cfg({"voice_tts": "clone"}))
        self.assertTrue(clone_tts.is_clone_cfg({"voice_tts": {"voice": "clone"}}))

    def test_fallback_when_clone_raises(self):
        cfg = {
            "voice_tts": "clone",
            "scenes": [
                {"type": "hook", "narr": "هل تعرف لماذا تفشل عاداتك؟"},
                {"type": "cta", "narr": "تابع ريدرز ميكس للمزيد."},
            ],
        }
        cache = tempfile.mkdtemp()

        def boom(*_a, **_k):
            raise RuntimeError("demo returned 503 queue full")

        buf = io.StringIO()

        def skip_edge(coro):
            coro.close()
            raise RuntimeError("skip real edge-tts in unit test")

        with mock.patch.object(clone_tts, "synthesize_scenes_clone", side_effect=boom):
            with mock.patch("tts.asyncio.run", side_effect=skip_edge):
                with redirect_stdout(buf):
                    result = tts.synthesize_scenes(cfg, cache)

        self.assertIsNotNone(result)
        self.assertEqual(result["mode"], "offline_fallback")
        log = buf.getvalue()
        self.assertIn("WARNING: cloned voice failed", log)
        self.assertIn("ar-SA-HamedNeural", log)
        self.assertIn("تحذير", log)

    def test_fallback_when_secrets_missing(self):
        cfg = {
            "voice_tts": {"voice": "clone"},
            "scenes": [{"type": "hook", "narr": "ابدأ بخطوة صغيرة اليوم ثم استمر."}],
        }
        saved = {k: os.environ.pop(k, None) for k in ("VOICE_REF_B64", "VOICE_REF_TEXT")}
        cache = tempfile.mkdtemp()
        buf = io.StringIO()
        try:
            def skip_edge(coro):
                coro.close()
                raise RuntimeError("skip real edge-tts in unit test")

            with mock.patch("tts.asyncio.run", side_effect=skip_edge):
                with redirect_stdout(buf):
                    result = tts.synthesize_scenes(cfg, cache)
            self.assertIsNotNone(result)
            self.assertIn(result["mode"], ("edge_tts", "offline_fallback"))
            self.assertIn("WARNING: cloned voice failed", buf.getvalue())
        finally:
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main(verbosity=2)
