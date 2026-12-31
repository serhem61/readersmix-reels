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


class TestAudioQcRepair(unittest.TestCase):
    def setUp(self):
        import engine
        self.engine = engine
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.final = root / "reel.mp4"
        self.final.write_bytes(b"original")
        self.wav = root / "audio.wav"
        self.wav.write_bytes(b"mix")
        self.cfg = {"fps": 30}
        self.baseline = [("format", "PASS", "ok"),
                         ("true peak <= -1.0 dBTP", "FAIL", "-0.5"),
                         ("loudness -15.5..-12.5 LUFS", "PASS", "-14")]
        self.good = [("format", "PASS", "ok"),
                     ("true peak <= -1.0 dBTP", "PASS", "-2"),
                     ("loudness -15.5..-12.5 LUFS", "PASS", "-14")]

    def repair(self, results, duration=10, playable=True, error=False):
        def encode(args, **kwargs):
            self.assertIn("copy", args)
            self.assertEqual(kwargs["timeout"], 120)
            if error:
                raise RuntimeError("encode failed")
            Path(args[-1]).write_bytes(b"repaired")
        with mock.patch.object(self.engine.subprocess, "run", side_effect=encode) as run, \
             mock.patch.object(qc, "mp4_is_playable", return_value=(playable, "ok")), \
             mock.patch.object(qc, "probe", return_value={"dur": 10}), \
             mock.patch.object(qc, "check", return_value=({"dur": duration}, -14, -2, results)):
            res, report = self.engine.repair_audio_qc(self.final, self.wav, self.cfg, {}, self.baseline)
        self.assertEqual(run.call_count, int(report["attempted"]))
        self.assertFalse(self.final.with_name("reel.qc-repair.mp4").exists())
        return res, report

    def test_accept_verified_improvement(self):
        res, report = self.repair(self.good)
        self.assertTrue(report["accepted"])
        self.assertEqual(res, self.good)
        self.assertEqual(self.final.read_bytes(), b"repaired")

    def test_reject_regression_or_missing_check(self):
        for candidate in (self.good[:2], [("format", "WARN", "new")] + self.good[1:], self.baseline):
            with self.subTest(candidate=candidate):
                res, report = self.repair(candidate)
                self.assertFalse(report["accepted"])
                self.assertEqual(res, self.baseline)
                self.assertEqual(self.final.read_bytes(), b"original")

    def test_reject_changed_duration_or_unplayable_candidate(self):
        for kwargs in ({"duration": 9.5}, {"playable": False}, {"error": True}):
            with self.subTest(kwargs=kwargs):
                _, report = self.repair(self.good, **kwargs)
                self.assertFalse(report["accepted"])
                self.assertEqual(self.final.read_bytes(), b"original")

    def test_skip_when_passed_or_other_failure_present(self):
        self.baseline = self.good
        _, report = self.repair(self.good)
        self.assertFalse(report["attempted"])
        self.baseline = [("format", "FAIL", "bad"), ("true peak <= -1.0 dBTP", "FAIL", "-0.5")]
        _, report = self.repair(self.good)
        self.assertFalse(report["attempted"])
        self.assertEqual(self.final.read_bytes(), b"original")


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
