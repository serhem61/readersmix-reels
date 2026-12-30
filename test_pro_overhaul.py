#!/usr/bin/env python3
"""Tests for the Readers Mix pro overhaul (audio sidechain, media relevance/grade, TTS tuning, music modes)."""
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image

import audio
import media
import tts
import validate
import writer


class TestAudioOverhaul(unittest.TestCase):
    def test_music_modes_supported(self):
        for mode in ("cinematic", "ambient", "lofi", "pad", "upbeat", "tension", "synth", "off"):
            self.assertIn(mode, validate.MUSIC_MODES)

    def test_sidechain_ducking_keeps_music_far_below_speech(self):
        sr = audio.SR
        dur = 4.0
        n = int(dur * sr)
        t = np.arange(n, dtype=np.float64) / sr
        # Simulated speech bursts (0.4s..1.8s and 2.2s..3.5s)
        voice_mono = np.zeros(n, dtype=np.float64)
        mask = ((t >= 0.4) & (t <= 1.8)) | ((t >= 2.2) & (t <= 3.5))
        voice_mono[mask] = 0.25 * np.sin(2 * np.pi * 240 * t[mask]) + 0.12 * np.sin(2 * np.pi * 1200 * t[mask])
        voice = np.stack([voice_mono, voice_mono], axis=1)

        m = audio.Mixer("mind", dur)
        m.pro([{"k": "hook_riser", "t": 0.0}, {"k": "whoosh", "t": 1.8}, {"k": "pop", "t": 2.4}], dur - 1.0)
        m.finish(music="ambient", bpm=80, sfx="soft", voice=voice)

        stats = audio.LAST_MIX_STATS
        self.assertTrue(stats, "Expected audio.LAST_MIX_STATS to be populated")
        self.assertGreaterEqual(stats["voice_to_music_gap_db"], 18.0)
        self.assertLessEqual(stats["voice_to_music_gap_db"], 28.0)
        self.assertIn(stats["sidechain_method"], ("ffmpeg_sidechaincompress", "scipy_envelope"))


class TestMediaOverhaul(unittest.TestCase):
    def test_rejects_irrelevant_maps_and_turbans(self):
        map_cand = {"title": "Street Map of Palisade Ave 1920", "tags": [{"name": "map"}], "width": 5000, "height": 4000}
        sc_map, _ = media.score_candidate("human eye closeup dark dramatic", map_cand)
        self.assertLess(sc_map, 0)

        dancer_cand = {"title": "Man dancing in turban at festival", "tags": [{"name": "festival"}], "width": 4000, "height": 3000}
        sc_dancer, _ = media.score_candidate("serious man face dark shadow portrait", dancer_cand)
        self.assertLess(sc_dancer, 0)

        good_cand = {
            "title": "Close up of human eye in dark studio lighting",
            "tags": [{"name": "eye"}, {"name": "portrait"}, {"name": "dark"}],
            "width": 1200,
            "height": 1600,
        }
        sc_good, _ = media.score_candidate("human eye closeup dark dramatic", good_cand)
        self.assertGreater(sc_good, 60.0)

    def test_grade_and_abstract_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "bg.jpg"
            meta = media._generate_fallback_bg(out, "psychology focus")
            self.assertTrue(out.exists())
            self.assertTrue(meta["is_abstract"])
            with Image.open(out) as im:
                self.assertEqual(im.size, (1200, 2133))
                # Ensure dark moody grade (mean luma < 90)
                arr = np.asarray(im, dtype=np.float32)
                self.assertLess(float(np.mean(arr)), 90.0)


class TestTtsAndWriterOverhaul(unittest.TestCase):
    def test_default_edge_tuning_is_energetic(self):
        parsed = tts._parse_tts_cfg({"voice_tts": True})
        self.assertEqual(parsed["voice"], tts.DEFAULT_EDGE_VOICE)
        self.assertEqual(parsed["rate"], tts.DEFAULT_EDGE_RATE)
        self.assertEqual(parsed["pitch"], tts.DEFAULT_EDGE_PITCH)

    def test_writer_accepts_new_music_modes(self):
        for mode in ("ambient", "lofi", "pad", "cinematic", "upbeat", "tension", "off"):
            self.assertIn(mode, writer.VALID_MUSIC)


if __name__ == "__main__":
    unittest.main(verbosity=2)
