#!/usr/bin/env python3
"""Unit tests for v5 speed optimizations and free Gemini Native TTS + whole-video fallback."""
import base64
import io
import json
import os
import shutil
import tempfile
import unittest
import urllib.error
import wave
from pathlib import Path
from unittest import mock
import numpy as np

def _write_tone_wav(path, seconds=1.0, sr=24000):
    t = np.arange(int(seconds * sr)) / sr
    x = (0.3 * np.sin(2 * np.pi * 220 * t) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x.tobytes())


import clone_tts
import engine
import gemini_tts
from test_review_fixes import mock_gemini_http
import tts


def _make_wav_bytes(samples, sr=24000):
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def _make_speech_with_pauses(durations_s, pause_s=0.45, sr=44100):
    """Build synthetic speech bursts (440 Hz tone) separated by true silence."""
    parts = []
    for idx, d in enumerate(durations_s):
        t = np.linspace(0, d, int(round(d * sr)), endpoint=False, dtype=np.float32)
        parts.append(0.5 * np.sin(2.0 * np.pi * (320.0 + idx * 40.0) * t))
        if idx < len(durations_s) - 1:
            parts.append(np.zeros(int(round(pause_s * sr)), dtype=np.float32))
    return np.concatenate(parts)


class _FakeHTTPResp:
    def __init__(self, obj):
        self._data = json.dumps(obj).encode("utf-8")

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class TestGeminiTTS(unittest.TestCase):
    def test_v38_vs_legacy_payload_schema(self):
        p38 = gemini_tts._build_request_payload(
            "مشهد أول <long pause> مشهد ثانٍ", "gemini-3.8-flash-tts", "Charon", "excited"
        )
        part38 = p38["contents"][0]["parts"][0]
        self.assertIn("speech_metadata", part38)
        self.assertEqual(part38["speech_metadata"]["style"], gemini_tts.STYLE_PROMPTS["excited"])
        self.assertIn("<long pause>", part38["text"])
        self.assertEqual(p38["generationConfig"]["responseModalities"], ["AUDIO"])
        self.assertEqual(p38["generationConfig"]["speechConfig"]["voiceConfig"]["voice"], "Charon")

        p25 = gemini_tts._build_request_payload(
            "مشهد أول <long pause> مشهد ثانٍ", "gemini-2.5-flash-preview-tts", "Charon", "calm"
        )
        part25 = p25["contents"][0]["parts"][0]
        self.assertNotIn("speech_metadata", part25)
        self.assertNotIn("<long pause>", part25["text"])
        self.assertTrue(part25["text"].startswith("Read the following Arabic narration verbatim"))
        self.assertEqual(p25["generationConfig"]["responseModalities"], ["AUDIO"])
        self.assertEqual(
            p25["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"],
            "Charon",
        )
        variants = gemini_tts._payload_variants(
            "مشهد أول <long pause> مشهد ثانٍ", "gemini-3.8-flash-tts", "Charon", "excited"
        )
        self.assertGreaterEqual(len(variants), 3)
        self.assertIn("speechMetadata", variants[1]["contents"][0]["parts"][0])
        self.assertTrue(
            variants[-1]["contents"][0]["parts"][0]["text"].startswith(
                "Read the following Arabic narration verbatim"
            )
        )

    def test_decode_wav_and_raw_pcm(self):
        t = np.linspace(0, 0.5, 12000, endpoint=False, dtype=np.float32)
        tone = 0.4 * np.sin(2 * np.pi * 440 * t)
        wav_b = _make_wav_bytes(tone, sr=24000)
        sig_w, sr_w = gemini_tts._decode_audio_bytes(wav_b, "audio/wav")
        self.assertEqual(sr_w, 24000)
        self.assertEqual(len(sig_w), 12000)

        raw_pcm = (tone * 32767.0).astype("<i2").tobytes()
        sig_p, sr_p = gemini_tts._decode_audio_bytes(raw_pcm, "audio/L16;codec=pcm;rate=24000")
        self.assertEqual(sr_p, 24000)
        self.assertEqual(len(sig_p), 12000)

    def test_silence_scene_splitting_and_word_alignment(self):
        texts = [
            "هل تعرف لماذا تفشل أغلب العادات؟",
            "السر ليس في الحماس، بل في الاستمرارية اليومية.",
            "تابع ريدرز ميكس للمزيد.",
        ]
        sig = _make_speech_with_pauses([2.0, 2.6, 1.5], pause_s=0.45, sr=gemini_tts.SR)
        segs = gemini_tts.split_audio_to_scenes(sig, texts, sr=gemini_tts.SR)
        self.assertIsNotNone(segs)
        self.assertEqual(len(segs), 3)
        for s in segs:
            self.assertGreater(len(s) / gemini_tts.SR, 1.0)

        words = gemini_tts.align_words_to_audio(segs[1], texts[1], sr=gemini_tts.SR, t_offset=3.0)
        self.assertEqual(len(words), len(texts[1].split()))
        self.assertGreaterEqual(words[0]["start"], 3.0)
        for a, b in zip(words, words[1:]):
            self.assertLessEqual(a["start"], b["start"])
            self.assertLess(a["start"], a["end"])

    def test_mock_gemini_api_429_retry_and_404_model_fallback(self):
        sig24 = _make_speech_with_pauses([1.4, 1.6], pause_s=0.45, sr=24000)
        wav_b64 = base64.b64encode(_make_wav_bytes(sig24, sr=24000)).decode("ascii")
        ok_resp = {
            "candidates": [{
                "content": {
                    "parts": [{"inlineData": {"mimeType": "audio/wav", "data": wav_b64}}]
                }
            }]
        }
        calls = []

        def fake_urlopen(req, timeout=120):
            calls.append(req.full_url)
            if len(calls) == 1:
                raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {"Retry-After": "0"}, io.BytesIO(b"quota"))
            if len(calls) == 2:
                raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b"missing"))
            return _FakeHTTPResp(ok_resp)

        cfg = {
            "voice_tts": "pro",
            "voice_style": "calm",
            "scenes": [
                {"type": "hook", "narr": "كيف تبني عادة قوية؟"},
                {"type": "cta", "narr": "تابع ريدرز ميكس."},
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            with mock_gemini_http(side_effect=fake_urlopen):
                with mock.patch("time.sleep", return_value=None):
                    res = gemini_tts.synthesize_scenes(cfg, Path(td), api_key="test-key")
            self.assertEqual(res["mode"], "gemini_tts")
            self.assertEqual(res["voice_engine"], "gemini_tts")
            self.assertEqual(res["voice_style"], "calm")
            self.assertEqual(res["model"], "gemini-3.8-flash-lite-tts")
            self.assertTrue(Path(res["voice_path"]).exists())
            self.assertGreater(len(res["captions"]), 0)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is required to decode narration audio")
    def test_whole_video_fallback_chain_clone_to_gemini(self):
        cfg = {
            "voice_tts": "clone",
            "voice_style": "excited",
            "scenes": [
                {"type": "hook", "narr": "معلومة سريعة تغير يومك."},
                {"type": "cta", "narr": "تابعنا الآن."},
            ],
        }
        gem_wav = Path(tempfile.mkdtemp()) / "fake_gem.wav"
        _write_tone_wav(gem_wav)
        fake_gem = {
            "voice_path": str(gem_wav),
            "voice": "gemini:Charon",
            "scenes": [],
            "captions": [],
            "total_dur": 5.0,
            "mode": "gemini_tts",
            "voice_engine": "gemini_fallback",
        }
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key"}):
                with mock.patch.object(clone_tts, "synthesize_scenes_clone", side_effect=RuntimeError("demo busy")):
                    with mock.patch.object(gemini_tts, "synthesize_scenes", return_value=fake_gem) as gm:
                        res = tts.synthesize_scenes(cfg, Path(td))
        self.assertEqual(res["voice_engine"], "gemini_fallback")
        gm.assert_called_once()

    def test_edge_naturalize_and_style_prosody(self):
        long_ar = "هذا النص الطويل يشرح الفكرة الأساسية لكن يحتاج إلى وقفة طبيعية أثناء القراءة"
        nat = tts._naturalize_arabic_text(long_ar)
        self.assertIn("، لكن", nat)
        self.assertEqual(tts._resolve_edge_prosody({"voice_style": "calm"}), ("-2%", "-1Hz"))
        self.assertEqual(tts._resolve_edge_prosody({"voice_style": "excited"}), ("+7%", "+1Hz"))

    def test_engine_direct_final_encode_flags(self):
        self.assertTrue(engine._can_direct_final_encode({"template": "pro", "grain": 0}))
        self.assertFalse(engine._can_direct_final_encode({"template": "pro", "grain": 2}))
        self.assertFalse(engine._can_direct_final_encode({"template": "explainer", "grain": 0}))
        cmd = engine._ffmpeg_chunk_cmd(30, Path("/tmp/c.mp4"), final_encode=True, crf=21)
        self.assertIn("bt709", cmd)
        self.assertIn("medium", cmd)
        self.assertEqual(cmd[cmd.index("-crf")+1], "21")  # explicit override
        default = engine._ffmpeg_chunk_cmd(30, Path("out.mp4"), final_encode=True)
        for flag, value in (("-crf", "23"), ("-maxrate", "6M"), ("-bufsize", "12M"),
                            ("-pix_fmt", "yuv420p"), ("-vcodec", "mjpeg")):
            self.assertEqual(default[default.index(flag)+1], value)


if __name__ == "__main__":
    unittest.main(verbosity=2)
