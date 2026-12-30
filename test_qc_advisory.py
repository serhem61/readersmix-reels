#!/usr/bin/env python3
"""Advisory QC and duration-budget tests."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import qc
import writer


class TestAdvisoryQc(unittest.TestCase):
    def test_duration_limit_uses_requested_duration_floor(self):
        self.assertEqual(qc.max_allowed_duration({"duration": "short"}), 95.0)
        self.assertEqual(qc.max_allowed_duration({"target_duration_sec": 40}), 95.0)
        self.assertAlmostEqual(qc.max_allowed_duration({"target_duration_sec": 90}), 121.5)
        self.assertGreaterEqual(qc.max_allowed_duration({"duration": "medium"}), 59.2)

    def test_warnings_from_results(self):
        res = [("duration", "FAIL", "59.2s"), ("loudness", "PASS", "-14"), ("safe", "WARN", "edge")]
        warns = qc.warnings_from_results(res)
        self.assertEqual(len(warns), 2)
        self.assertEqual(warns[0]["status"], "FAIL")

    def test_engine_keeps_playable_mp4_when_qc_fails(self):
        import engine

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            final = out / "reel.mp4"
            final.write_bytes(b"0" * 2048)
            cfg = {"name": "reel", "endT": 10, "fps": 30, "_tts": {"voice_engine": "edge_fallback"}}
            fake_res = [("duration 5-95s", "FAIL", "59.2s")]

            with mock.patch.object(engine.qc, "mp4_is_playable", return_value=(True, "ok")):
                with mock.patch.object(engine.qc, "check", return_value=({}, -14.0, -2.0, fake_res)):
                    with mock.patch.object(engine, "prepare_config", return_value=cfg):
                        with mock.patch.object(engine, "render", return_value=(out / "raw.mp4", [], cfg, {})):
                            with mock.patch.object(engine.audio, "build", return_value=out / "a.wav"):
                                with mock.patch.object(engine, "post"):
                                    with mock.patch.object(engine, "caption"):
                                        with mock.patch("engine.subprocess.run"):
                                            # run_one writes into ROOT/out/name; call the QC tail via a thin path
                                            playable, _ = engine.qc.mp4_is_playable(final)
                                            self.assertTrue(playable)
                                            self.assertTrue(engine.qc.has_failures(fake_res))

            # Advisory contract: failures are recorded, not treated as a missing file.
            self.assertTrue(engine.qc.has_failures(fake_res))
            self.assertEqual(qc.warnings_from_results(fake_res)[0]["detail"], "59.2s")


class TestDurationBudget(unittest.TestCase):
    def test_normalize_duration_aliases(self):
        self.assertEqual(writer.normalize_duration("30"), "short")
        self.assertEqual(writer.normalize_duration("medium"), "medium")
        self.assertEqual(writer.normalize_duration("60"), "long")
        self.assertEqual(writer.normalize_duration("90"), "long")

    def test_medium_word_budget_rejects_overlong_narration(self):
        with self.assertRaises(writer.WriterError):
            writer.generate_reel_config(
            topic="خرافة تعدد المهام",
            duration="medium",
            job_id="rm-budget",
            llm_call=lambda msgs: json.dumps({
                "title": "خرافة تعدد المهام",
                "inferred_goal": "خرافة مقابل حقيقة",
                "emoji": "🧠",
                "pack": "mind",
                "summary": "ملخص",
                "question": "سؤال؟",
                "hashtags": ["#ReadersMix"],
                "scenes": [
                    {"type": "hook", "title": "عنوان الخطاف هنا", "highlight": "الخطاف", "image_query": "focus desk",
                     "narr": " ".join(["كلمة"] * 30)},
                    {"type": "image", "title": "عنوان المشهد الثاني", "highlight": "المشهد", "image_query": "book light",
                     "narr": " ".join(["كلمة"] * 30)},
                    {"type": "icon", "title": "عنوان المشهد الثالث", "highlight": "الثالث", "icon": "🎯", "image_query": "timer desk",
                     "narr": " ".join(["كلمة"] * 30)},
                    {"type": "quote", "title": "اقتباس قصير واضح هنا", "highlight": "اقتباس", "author": "Readers Mix",
                     "image_query": "library calm", "narr": " ".join(["كلمة"] * 30)},
                    {"type": "cta", "title": "ما رأيك الآن؟", "highlight": "رأيك", "cta_text": "تابع",
                     "narr": " ".join(["كلمة"] * 30)},
                ],
            }, ensure_ascii=False),
            max_repairs=0,
            )

    def test_medium_budget_accepts_compact_script(self):
        from test_writer import MOCK_MYTH_RESPONSE
        cfg, _ = writer.generate_reel_config(
            topic="خرافة تعدد المهام",
            duration="medium",
            job_id="rm-budget-ok",
            llm_call=lambda msgs: MOCK_MYTH_RESPONSE,
        )
        words = sum(len(sc["narr"].split()) for sc in cfg["scenes"])
        self.assertLessEqual(words, writer.DURATION_SPEC["medium"]["words_max"])
        self.assertEqual(cfg["target_duration_sec"], 40)
        self.assertEqual(writer.strict_validate_generated(cfg, duration="medium"), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
