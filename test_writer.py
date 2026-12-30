#!/usr/bin/env python3
"""Unit tests for backend/writer.py (mock LLM responses, repair loop, validation, script formatting)."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import validate
import writer


MOCK_MYTH_RESPONSE = json.dumps({
    "title": "خرافة تعدد المهام",
    "inferred_goal": "خرافة مقابل حقيقة",
    "emoji": "🧠",
    "pack": "mind",
    "summary": "هل يضاعف تعدد المهام إنتاجيتك فعلًا؟ إليك الحقيقة العملية.",
    "question": "هل تفضّل التركيز على مهمة واحدة أم عدة مهام؟",
    "hashtags": ["#التركيز", "#إنتاجية", "#تطوير_الذات", "#ريدرز_ميكس", "#ReadersMix"],
    "scenes": [
        {
            "type": "hook",
            "badge": "خرافة شائعة",
            "title": "تعدد المهام يسرق تركيزك",
            "highlight": "يسرق تركيزك",
            "subtitle": "الدماغ لا يفعل شيئين بعمق معًا",
            "image_query": "focused desk laptop notebook",
            "narr": "كثيرون يظنون أن فتح عشر مهام معًا يعني إنتاجية أعلى، لكن العكس هو الصحيح."
        },
        {
            "type": "compare",
            "badge": "الحقيقة 01",
            "title": "كيف يعمل الانتباه؟",
            "bad_label": "الخرافة",
            "bad": "أنجز أسرع حين أبدّل بين المهام باستمرار",
            "good_label": "الحقيقة",
            "good": "كل تبديل يشتّت انتباهك ويستهلك طاقتك الذهنية",
            "transition": "whip_left",
            "narr": "ما تسميه تعدد مهام هو في الواقع تبديل سريع ومُرهق يفقدك عمق الفهم."
        },
        {
            "type": "icon",
            "badge": "الحل العملي",
            "icon": "🎯",
            "title": "مهمة واحدة لمدة 25 دقيقة",
            "highlight": "مهمة واحدة",
            "subtitle": "أغلق الإشعارات وأنهِ ما بدأت",
            "image_query": "minimal timer workspace",
            "transition": "zoom_blur",
            "narr": "جرّب أن تختار مهمة واحدة واضحة وتمنحها خمسًا وعشرين دقيقة دون أي مقاطعة."
        },
        {
            "type": "quote",
            "badge": "قاعدة ذهبية",
            "title": "الإنجاز العميق ثمرة التركيز لا كثرة الانشغال",
            "highlight": "ثمرة التركيز",
            "author": "Readers Mix",
            "image_query": "calm library reading warm light",
            "transition": "light_leak",
            "narr": "تذكّر دائمًا أن الإنجاز الحقيقي هو ثمرة التركيز الهادئ لا كثرة الانشغال."
        },
        {
            "type": "cta",
            "title": "ما أول مهمة ستنهيها اليوم؟",
            "highlight": "أول مهمة",
            "cta_text": "تابع Readers Mix 💚",
            "transition": "flash",
            "narr": "اكتب أول مهمة ستنجزها اليوم في التعليقات، وتابع ريدرز ميكس للمزيد."
        }
    ]
}, ensure_ascii=False)


MOCK_EDUCATIONAL_FENCED = "إليك الإعداد:\n```json\n" + json.dumps({
    "title": "كيف تبني عادة القراءة اليومية",
    "inferred_goal": "شرح وتعليم (كيف)",
    "emoji": "📖",
    "pack": "discipline",
    "summary": "خطوات بسيطة تجعل القراءة عادة يومية ممتعة وثابتة.",
    "question": "كم صفحة تقرأ يوميًا؟",
    "hashtags": ["#القراءة", "#كتب", "#عادات"],
    "scenes": [
        {
            "type": "hook",
            "badge": "عادة القراءة",
            "title": "لماذا تتوقف عن القراءة بعد أسبوع؟",
            "highlight": "تتوقف عن القراءة",
            "subtitle": "المشكلة في البداية الثقيلة لا فيك",
            "image_query": "open book coffee morning",
            "narr": "معظمنا يبدأ القراءة بحماس كبير ثم يتوقف بعد أيام لأن الهدف يكون أكبر من طاقته."
        },
        {
            "type": "stat",
            "badge": "الخطوة 01",
            "value": 10,
            "suffix": "د",
            "ring_pct": 0.72,
            "title": "ابدأ بعشر دقائق فقط يوميًا",
            "highlight": "عشر دقائق",
            "subtitle": "هدف صغير يصعب تأجيله",
            "image_query": "clock book cozy lamp",
            "transition": "zoom_blur",
            "narr": "ابدأ بعشر دقائق فقط كل يوم، فالعادة الصغيرة المستمرة تتفوق على الحماس المؤقت."
        },
        {
            "type": "checklist",
            "badge": "ثلاثية الاستمرار",
            "title": "اجعل الكتاب أمام عينيك",
            "highlight": "أمام عينيك",
            "items": ["ضع الكتاب بجانب سريرك", "اقرأ في وقت ثابت", "دوّن فكرة واحدة يوميًا"],
            "transition": "whip_right",
            "narr": "ضع الكتاب في مكان واضح، واربطه بوقت ثابت كالصباح أو قبل النوم، ودوّن فكرة واحدة أعجبتك."
        },
        {
            "type": "cta",
            "title": "ما الكتاب الذي تقرؤه الآن؟",
            "highlight": "الكتاب",
            "cta_text": "تابع Readers Mix 💚",
            "transition": "flash",
            "narr": "شاركنا اسم الكتاب الذي تقرؤه الآن في التعليقات، وتابع ريدرز ميكس لكل جديد."
        }
    ]
}, ensure_ascii=False) + "\n```"


class TestWriter(unittest.TestCase):
    def test_myth_topic_validates_and_formats_script(self):
        cfg, prov = writer.generate_reel_config(
            topic="خرافة تعدد المهام",
            goal="auto",
            duration="medium",
            voice="ar-SA-HamedNeural",
            music="cinematic",
            job_id="rm-test-myth",
            llm_call=lambda msgs: MOCK_MYTH_RESPONSE,
        )
        self.assertEqual(prov, "injected")
        self.assertEqual(cfg["template"], "pro")
        self.assertEqual(cfg["name"], "rm-test-myth")
        self.assertEqual(cfg["voice_tts"]["voice"], "ar-SA-HamedNeural")
        errs, _ = validate.validate_config(cfg)
        self.assertEqual(errs, [])
        script = writer.format_script_text(cfg)
        self.assertIn("العنوان: خرافة تعدد المهام", script)
        self.assertIn("على الشاشة:", script)
        self.assertIn("التعليق الصوتي:", script)

    def test_fenced_json_and_brand_hashtags(self):
        cfg, _ = writer.generate_reel_config(
            topic="كيف تبني عادة القراءة اليومية",
            goal="educational",
            duration="short",
            voice="ar-DZ-IsmaelNeural",
            music="upbeat",
            job_id="rm-test-read",
            llm_call=lambda msgs: MOCK_EDUCATIONAL_FENCED,
        )
        self.assertIn("#ReadersMix", cfg["hashtags"])
        self.assertIn("#ريدرز_ميكس", cfg["hashtags"])
        self.assertEqual(cfg["music"], "upbeat")
        self.assertEqual(cfg["voice_tts"]["voice"], "ar-DZ-IsmaelNeural")
        errs = writer.strict_validate_generated(cfg, duration="short")
        self.assertEqual(errs, [])

    def test_clone_voice_sets_voice_tts_clone(self):
        cfg, _ = writer.generate_reel_config(
            topic="خرافة تعدد المهام",
            duration="short",
            voice="clone",
            job_id="rm-test-clone",
            llm_call=lambda msgs: MOCK_MYTH_RESPONSE,
        )
        self.assertEqual(cfg["voice_tts"], "clone")
        errs, _ = validate.validate_config(cfg)
        self.assertEqual(errs, [])

    def test_repair_loop_recovers_from_bad_first_attempt(self):
        calls = []
        def flaky_llm(msgs):
            calls.append(len(msgs))
            if len(calls) == 1:
                # Bad JSON: missing cta and missing compare fields
                return json.dumps({
                    "title": "اختبار",
                    "scenes": [
                        {"type": "image", "title": "خطأ", "narr": "نص قصير"},
                        {"type": "compare", "title": "مقارنة", "narr": "نص آخر"}
                    ]
                }, ensure_ascii=False)
            return MOCK_MYTH_RESPONSE

        cfg, _ = writer.generate_reel_config(
            topic="خرافة تعدد المهام",
            job_id="rm-test-repair",
            llm_call=flaky_llm,
            max_repairs=2,
        )
        self.assertEqual(len(calls), 2)
        self.assertGreater(calls[1], calls[0])
        self.assertEqual(cfg["scenes"][0]["type"], "hook")
        self.assertEqual(cfg["scenes"][-1]["type"], "cta")

    def test_no_keys_raises_clear_arabic_error(self):
        saved = {k: os.environ.pop(k, None) for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "LLM_API_KEY", "OPENROUTER_API_KEY")}
        try:
            with self.assertRaises(writer.WriterError) as ctx:
                writer.generate_reel_config(topic="كيف تركز أكثر")
            msg = str(ctx.exception)
            self.assertIn("GEMINI_API_KEY", msg)
            self.assertIn("30 يوليو 2026", msg)
        finally:
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v

    def test_default_gemini_model_order_and_llm_model_override(self):
        saved = {k: os.environ.get(k) for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "LLM_API_KEY", "OPENROUTER_API_KEY", "LLM_MODEL")}
        try:
            os.environ["GEMINI_API_KEY"] = "test-gemini-key"
            for k in ("GROQ_API_KEY", "LLM_API_KEY", "OPENROUTER_API_KEY"):
                os.environ.pop(k, None)
            os.environ.pop("LLM_MODEL", None)
            names = [name for name, _ in writer.build_default_providers()]
            self.assertEqual(names[0], "Gemini/gemini-3.5-flash-lite")
            self.assertEqual(names[1], "Gemini/gemini-3.5-flash")
            self.assertIn("Gemini/gemini-3.8-flash", names)
            self.assertIn("Gemini/gemini-3.6-flash", names)
            self.assertEqual(names[-2:], ["Gemini/gemini-2.5-flash", "Gemini/gemini-2.5-flash-lite"])
            os.environ["LLM_MODEL"] = "gemini-3.8-flash"
            names = [name for name, _ in writer.build_default_providers()]
            self.assertEqual(names[0], "Gemini/gemini-3.8-flash")
            self.assertEqual(names.count("Gemini/gemini-3.8-flash"), 1)
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_gemini_404_uses_suggested_model_and_hides_key(self):
        writer._gemini_list_cache.clear()
        calls = []

        def fake_post(url, payload, headers, timeout=60):
            calls.append((url, dict(headers)))
            self.assertNotIn("test-secret-key", url)
            self.assertEqual(headers.get("x-goog-api-key"), "test-secret-key")
            if url.endswith("/models/gemini-2.5-flash:generateContent"):
                raise writer.WriterError(
                    "HTTP 404 from https://generativelanguage.googleapis.com/v1beta/models/"
                    "gemini-2.5-flash:generateContent: This model models/gemini-2.5-flash is no "
                    "longer available to new users. Please update your code to use models/gemini-3.5-flash-lite"
                )
            if url.endswith("/models/gemini-3.5-flash-lite:generateContent"):
                return {"candidates": [{"content": {"parts": [{"text": MOCK_MYTH_RESPONSE}]}}]}
            raise writer.WriterError(f"unexpected url {url}")

        with mock.patch.object(writer, "_http_post_json", side_effect=fake_post):
            with mock.patch.object(writer, "_list_gemini_flash_models", return_value=["gemini-3.8-flash"]):
                text = writer._call_gemini_resilient(
                    [{"role": "user", "content": "hi"}],
                    "test-secret-key",
                    "gemini-2.5-flash",
                )
        self.assertIn("خرافة تعدد المهام", text)
        self.assertTrue(any(url.endswith("/models/gemini-3.5-flash-lite:generateContent") for url, _ in calls))
        joined = " ".join(url for url, _ in calls)
        self.assertNotIn("test-secret-key", joined)

    def test_gemini_404_falls_back_to_list_models(self):
        writer._gemini_list_cache.clear()
        posts = []
        gets = []

        def fake_post(url, payload, headers, timeout=60):
            posts.append(url)
            self.assertNotIn("test-secret-key", url)
            if "gemini-2.5-flash-lite:generateContent" in url:
                raise writer.WriterError(
                    "HTTP 404 from https://generativelanguage.googleapis.com/v1beta/models/"
                    "gemini-2.5-flash-lite:generateContent: model is no longer available"
                )
            if "gemini-3.8-flash:generateContent" in url:
                return {"candidates": [{"content": {"parts": [{"text": MOCK_MYTH_RESPONSE}]}}]}
            raise writer.WriterError(f"HTTP 404 from {url}: gone")

        def fake_get(url, headers, timeout=60):
            gets.append(url)
            self.assertNotIn("test-secret-key", url)
            self.assertEqual(headers.get("x-goog-api-key"), "test-secret-key")
            self.assertIn("/v1beta/models", url)
            return {
                "models": [
                    {
                        "name": "models/gemini-3.1-flash-lite",
                        "supportedGenerationMethods": ["generateContent"],
                    },
                    {
                        "name": "models/gemini-3.8-flash",
                        "supportedGenerationMethods": ["generateContent"],
                    },
                    {
                        "name": "models/gemini-3.8-flash-tts",
                        "supportedGenerationMethods": ["generateContent"],
                    },
                    {
                        "name": "models/gemini-3.8-flash",
                        "supportedGenerationMethods": ["embedContent"],
                    },
                ]
            }

        with mock.patch.object(writer, "_http_post_json", side_effect=fake_post):
            with mock.patch.object(writer, "_http_get_json", side_effect=fake_get):
                text = writer._call_gemini_resilient(
                    [{"role": "user", "content": "hi"}],
                    "test-secret-key",
                    "gemini-2.5-flash-lite",
                )
                # Second retirement should reuse the cached ListModels result.
                writer._call_gemini_resilient(
                    [{"role": "user", "content": "hi"}],
                    "test-secret-key",
                    "gemini-2.5-flash-lite",
                )
        self.assertIn("خرافة تعدد المهام", text)
        self.assertEqual(len(gets), 1)
        self.assertTrue(any("gemini-3.8-flash:generateContent" in url for url in posts))
        self.assertFalse(any("flash-tts" in url for url in posts))

    def test_write_sample_for_preview(self):
        cfg, _ = writer.generate_reel_config(
            topic="خرافة تعدد المهام",
            job_id="rm-preview-myth",
            llm_call=lambda msgs: MOCK_MYTH_RESPONSE,
        )
        out_dir = Path(tempfile.gettempdir()) / "rm_writer_test"
        out_dir.mkdir(exist_ok=True)
        cfg_path = out_dir / "rm-preview-myth.json"
        scr_path = out_dir / "rm-preview-myth_script.txt"
        cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        scr_path.write_text(writer.format_script_text(cfg), encoding="utf-8")
        validate.assert_valid_config(cfg, cfg_path=cfg_path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
