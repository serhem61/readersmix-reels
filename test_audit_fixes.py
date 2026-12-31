#!/usr/bin/env python3
"""Regression tests for the verified audit fixes (narration presence, budgets, caches, licenses)."""
import io
import json
import os
import shutil
import tempfile
import time
import unittest
import urllib.error
import wave
from pathlib import Path
from unittest import mock

import numpy as np

import gemini_tts
from test_review_fixes import mock_gemini_http
import media
import tts
import writer


def write_tone(path, seconds=1.0, sr=24000, amp=0.3):
    t = np.arange(int(seconds * sr)) / sr
    x = (amp * np.sin(2 * np.pi * 220 * t) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(x.tobytes())


SCENES = [
    {"type": "hook", "narr": "هل تعرف لماذا تنسى ما تقرأ؟"},
    {"type": "cta", "narr": "تابع ريدرز ميكس للمزيد."},
]


def fail_edge(coro):
    coro.close()
    raise RuntimeError("edge-tts offline")


class TestNarrationPresence(unittest.TestCase):
    def test_all_tts_fail_raises_instead_of_silent_video(self):
        cfg = {"voice_tts": "pro", "scenes": SCENES}
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
                with mock.patch("tts.asyncio.run", side_effect=fail_edge) as run:
                    with self.assertRaises(tts.NarrationError):
                        tts.synthesize_scenes(cfg, td)
            self.assertEqual(run.call_count, tts.EDGE_TTS_ATTEMPTS)

    def test_edge_retry_succeeds_on_second_attempt(self):
        cfg = {"voice_tts": {"voice": "ar-SA-HamedNeural"}, "scenes": SCENES}
        calls = {"n": 0}

        def flaky(coro):
            calls["n"] += 1
            if calls["n"] == 1:
                coro.close()
                raise RuntimeError("transient")
            return coro.close() or [(None, [])] * len(SCENES)

        with tempfile.TemporaryDirectory() as td:
            with mock.patch("tts.asyncio.run", side_effect=flaky):
                # second attempt returns no audio -> still a narration failure, but retry happened
                with self.assertRaises(tts.NarrationError):
                    tts.synthesize_scenes(cfg, td)
        self.assertEqual(calls["n"], 2)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is required to decode narration audio")
    def test_voice_file_problem_detects_missing_and_silent(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertIsNotNone(tts.voice_file_problem(None))
            self.assertIsNotNone(tts.voice_file_problem(Path(td) / "nope.wav"))
            silent = Path(td) / "silent.wav"
            write_tone(silent, amp=0.0)
            self.assertIsNotNone(tts.voice_file_problem(silent))
            good = Path(td) / "good.wav"
            write_tone(good)
            self.assertIsNone(tts.voice_file_problem(good))

    def test_gemini_result_without_audio_falls_back_to_edge(self):
        cfg = {"voice_tts": "pro", "scenes": SCENES}
        bad = {"voice_path": "/nonexistent/gem.wav", "voice_engine": "gemini_tts"}
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(gemini_tts, "synthesize_scenes", return_value=bad):
                with mock.patch("tts.asyncio.run", side_effect=fail_edge) as run:
                    with self.assertRaises(tts.NarrationError):
                        tts.synthesize_scenes(cfg, td)
            self.assertGreaterEqual(run.call_count, 1)

    def test_engine_refuses_tts_reel_without_voice(self):
        import engine
        with tempfile.TemporaryDirectory() as td:
            cfg = {"name": "no-voice", "template": "pro", "voice_tts": "pro", "scenes": SCENES}
            cp = Path(td) / "cfg.json"
            cp.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
            silent_result = {"voice_path": None, "mode": "offline_fallback", "captions": []}
            with mock.patch.object(engine.validate, "assert_valid_config", return_value=None):
                with mock.patch.object(engine.styles, "resolve_style_runtime", return_value={}):
                    with mock.patch.object(engine.tts, "synthesize_scenes", return_value=silent_result):
                        with mock.patch.object(engine.media, "resolve_scene_media", return_value=[]):
                            with self.assertRaises(tts.NarrationError):
                                engine.prepare_config(cp)


class TestGeminiBudgetAndCache(unittest.TestCase):
    def test_budget_exhausted_raises_quickly(self):
        gemini_tts._BUDGET["deadline"] = time.monotonic() - 1
        try:
            with mock_gemini_http() as uo:
                with self.assertRaises(gemini_tts.GeminiTTSBudgetExceeded):
                    gemini_tts._call_gemini_tts_api("مرحبا", "k", "Charon", "excited")
                uo.assert_not_called()
        finally:
            gemini_tts._BUDGET["deadline"] = None

    def test_429_moves_to_next_model_after_one_retry(self):
        calls = []

        def fake_urlopen(req, timeout=None):
            calls.append(req.full_url)
            raise urllib.error.HTTPError(req.full_url, 429, "rate", {"Retry-After": "0"}, io.BytesIO(b"{}"))

        with mock_gemini_http(side_effect=fake_urlopen):
            with mock.patch("time.sleep"):
                with self.assertRaises(RuntimeError):
                    gemini_tts._call_gemini_tts_api("مرحبا", "k", "Charon", "excited")
        per_model = {}
        for u in calls:
            per_model[u] = per_model.get(u, 0) + 1
        self.assertEqual(len(per_model), len(gemini_tts.DEFAULT_GEMINI_TTS_MODELS))
        # at most 2 requests per schema variant per model (1 try + 1 retry)
        self.assertTrue(all(v <= 2 * 4 for v in per_model.values()), per_model)

    def test_cache_key_includes_requested_model(self):
        cfg = {"voice_tts": "pro", "scenes": SCENES}
        keys = []

        def fake_uncached(cfg, scenes, narr_list, style_name, voice_name, api_key, wav_file, meta_file, fb):
            keys.append(Path(wav_file).name)
            return {"voice_path": str(wav_file)}

        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(gemini_tts, "_synthesize_uncached", side_effect=fake_uncached):
                with mock.patch.dict(os.environ, {"GEMINI_TTS_MODEL": "model-a"}):
                    gemini_tts.synthesize_scenes(cfg, td, api_key="k")
                with mock.patch.dict(os.environ, {"GEMINI_TTS_MODEL": "model-b"}):
                    gemini_tts.synthesize_scenes(cfg, td, api_key="k")
        self.assertEqual(len(keys), 2)
        self.assertNotEqual(keys[0], keys[1])
        self.assertIsNone(gemini_tts._BUDGET["deadline"])


class TestWriterRetry(unittest.TestCase):
    def test_writer_retries_429_then_succeeds(self):
        ok = mock.MagicMock()
        ok.__enter__.return_value.read.return_value = b'{"ok": true}'
        err = urllib.error.HTTPError("u", 429, "rate", {"Retry-After": "0"}, io.BytesIO(b"{}"))
        with mock.patch("urllib.request.urlopen", side_effect=[err, ok]) as uo:
            with mock.patch("time.sleep"):
                res = writer._http_post_json("https://example.invalid", {}, {})
        self.assertEqual(res, {"ok": True})
        self.assertEqual(uo.call_count, 2)

    def test_writer_gives_up_after_bounded_retries(self):
        def always_429(*a, **k):
            raise urllib.error.HTTPError("u", 503, "busy", {}, io.BytesIO(b"{}"))
        with mock.patch("urllib.request.urlopen", side_effect=always_429) as uo:
            with mock.patch("time.sleep"):
                with self.assertRaises(writer.WriterError):
                    writer._http_post_json("https://example.invalid", {}, {})
        self.assertEqual(uo.call_count, 3)


class TestMediaFixes(unittest.TestCase):
    def test_license_allowlist(self):
        for lic in ("CC0", "CC0 1.0", "Public domain", "CC BY 4.0", "CC BY 2.0", "CC-BY-3.0"):
            self.assertTrue(media.license_allowed(lic), lic)
        for lic in ("CC BY-SA 4.0", "CC BY-NC 2.0", "CC BY-ND 4.0", "GFDL", "", "CC"):
            self.assertFalse(media.license_allowed(lic), lic)

    def test_duplicate_queries_fetched_once(self):
        cfg = {"scenes": [
            {"image_query": "reading book"},
            {"image_query": "Reading Book"},
            {"image_query": "library"},
        ]}
        calls = []

        def fake_fetch(q, cache_root, grade_mode="emerald"):
            calls.append(q)
            p = Path(cache_root) / (q.strip().lower().replace(" ", "_") + ".jpg")
            p.write_bytes(b"x")
            return {"local_path": str(p), "license": "CC0", "is_abstract": True}

        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(media, "fetch_image", side_effect=fake_fetch):
                media.resolve_scene_media(cfg, td, td, td)
        self.assertEqual(len(calls), 2)
        self.assertEqual(cfg["scenes"][0]["image_uri"], cfg["scenes"][1]["image_uri"])


class TestWorkflowFixes(unittest.TestCase):
    WF = Path(__file__).resolve().parent / ".github" / "workflows" / "render.yml"

    def test_workflow_hardening(self):
        text = self.WF.read_text(encoding="utf-8")
        self.assertIn("fetch-depth: 2", text)
        # The regression gate lives in tests.yml; production retains per-reel QC.
        gate = self.WF.with_name("tests.yml").read_text(encoding="utf-8")
        self.assertIn("python -m unittest discover", gate)
        self.assertIn("pull_request:", gate)
        self.assertIn("mp4_is_playable", text)
        self.assertNotIn("python -m unittest discover", text)
        self.assertNotIn("gh release delete", text)
        self.assertIn("gh release upload", text)
        self.assertIn("p.chromium.launch", text)
        self.assertIn("Could not diff HEAD~1..HEAD", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
