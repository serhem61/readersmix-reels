import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ["RMR_CAPTION_OFFLINE"] = "1"
os.environ["RMR_CAPTION_NO_RELEASE_HISTORY"] = "1"

import caption_pack as cp

NARR = (
    "هل تنسى أغلب أفكار الكتاب بعد أيام قليلة من قراءته؟\n"
    "المشكلة ليست في ذاكرتك، بل في القراءة السلبية دون تفاعل.\n"
    "أولًا، توقّف دقيقة بعد كل فصل واسأل نفسك ما الفكرة الأهم.\n"
    "ثانيًا، لخّص الفصل بكلماتك.\n"
    "تابع ريدرز ميكس واكتب رأيك بالتعليقات!"
)
TOPIC = "لماذا تنسى ما تقرأه بعد أيام؟"
CFG = {"title": TOPIC, "inferred_goal": "شرح", "scenes": [{"narr": s} for s in NARR.split("\n")]}

GOOD = """TITLE:
لماذا تنسى ما تقرأه بعد أيام؟

CAPTION:
هل خرجت من كتاب ولم تتذكر منه إلا القليل؟

القراءة السلبية دون تفاعل تجعل الأفكار تمرّ سريعًا، بينما التوقف بعد كل فصل وتلخيصه بكلماتك يصنع فرقًا.

ما الكتاب الذي تتمنى ألا تنسى أفكاره؟

HASHTAGS:
#القراءة #الكتب #لماذا_ننسى #تلخيص_الكتب #عادات_القراءة #تطوير_الذات #ReadersMix
"""


class ParserTests(unittest.TestCase):
    def test_parses_three_sections(self):
        p = cp.parse_pack(GOOD)
        self.assertEqual(p["title"], "لماذا تنسى ما تقرأه بعد أيام؟")
        self.assertTrue(p["caption"].startswith("هل خرجت من كتاب"))
        self.assertIn("#ReadersMix", p["hashtags_text"])
        self.assertFalse(p["prose"])

    def test_missing_section_rejected(self):
        self.assertIsNone(cp.parse_pack(GOOD.replace("CAPTION:", "BODY:")))
        self.assertIsNone(cp.parse_pack(""))

    def test_prose_before_sections_detected(self):
        p = cp.parse_pack("بالتأكيد! إليك الحزمة:\n" + GOOD)
        self.assertTrue(p["prose"])
        pack, errs = cp.validate_pack(p, NARR, TOPIC)
        self.assertIsNone(pack)
        self.assertIn("prose outside sections", errs)

    def test_code_fence_is_tolerated(self):
        fence = chr(96) * 3
        p = cp.parse_pack(fence + "\n" + GOOD + fence)
        self.assertIsNotNone(p)
        self.assertFalse(p["prose"])

    def test_wrong_order_rejected(self):
        bad = "HASHTAGS:\n#a\n\nTITLE:\nx\n\nCAPTION:\ny\n"
        self.assertIsNone(cp.parse_pack(bad))


class HashtagTests(unittest.TestCase):
    def test_brand_added_when_missing(self):
        tags = cp.normalize_hashtags(["#أ", "#ب"])
        self.assertIn("#ReadersMix", tags)

    def test_deduplicated(self):
        tags = cp.normalize_hashtags(["#كتب", "#كتب", "#ReadersMix", "#readersmix", "قراءة"])
        self.assertEqual(tags.count("#كتب"), 1)
        self.assertEqual(sum(1 for t in tags if t.lower() == "#readersmix"), 1)
        self.assertIn("#قراءة", tags)

    def test_more_than_ten_trimmed_keeping_brand(self):
        tags = cp.normalize_hashtags([f"#وسم{i}" for i in range(14)])
        self.assertEqual(len(tags), 10)
        self.assertIn("#ReadersMix", tags)

    def test_validated_pack_has_7_to_10_tags_with_brand(self):
        few = GOOD.replace("#القراءة #الكتب #لماذا_ننسى #تلخيص_الكتب #عادات_القراءة #تطوير_الذات #ReadersMix", "#القراءة #ReadersMix")
        pack, errs = cp.validate_pack(cp.parse_pack(few), NARR, TOPIC)
        self.assertEqual(errs, [])
        self.assertTrue(7 <= len(pack["hashtags"]) <= 10)
        self.assertIn("#ReadersMix", pack["hashtags"])
        for t in pack["hashtags"]:
            self.assertTrue(t.startswith("#"))

    def test_brand_always_present_in_fallback(self):
        for cfg_path in sorted(Path("configs").glob("*.json")):
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            pack = cp.fallback_pack(cp.topic_of(cfg), cp.narration_of(cfg))
            self.assertIn("#ReadersMix", pack["hashtags"], cfg_path)
            self.assertTrue(7 <= len(pack["hashtags"]) <= 10, (cfg_path, pack["hashtags"]))


class NumberTests(unittest.TestCase):
    def test_invented_number_in_title_rejected(self):
        bad = GOOD.replace("TITLE:\nلماذا تنسى ما تقرأه بعد أيام؟", "TITLE:\n5 أسباب تجعلك تنسى ما تقرأه")
        pack, errs = cp.validate_pack(cp.parse_pack(bad), NARR, TOPIC)
        self.assertIsNone(pack)
        self.assertIn("unsupported number in title", errs)

    def test_invented_percent_in_caption_rejected(self):
        bad = GOOD.replace("يصنع فرقًا.", "يرفع التذكر 80%.")
        pack, errs = cp.validate_pack(cp.parse_pack(bad), NARR, TOPIC)
        self.assertIsNone(pack)
        self.assertIn("unsupported number in caption", errs)

    def test_supported_number_allowed(self):
        narr = NARR + "\nاقرأ 10 دقائق يوميًا."
        ok = GOOD.replace("TITLE:\nلماذا", "TITLE:\n10 دقائق: لماذا")
        pack, errs = cp.validate_pack(cp.parse_pack(ok), narr, TOPIC)
        self.assertEqual(errs, [])

    def test_fallback_invents_no_numbers(self):
        for cfg_path in sorted(Path("configs").glob("*.json")):
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            narr, topic = cp.narration_of(cfg), cp.topic_of(cfg)
            pack = cp.fallback_pack(topic, narr)
            src = narr
            self.assertTrue(cp._numbers_ok(pack["title"], src), cfg_path)
            self.assertTrue(cp._numbers_ok(pack["caption"], src), cfg_path)
            for t in pack["hashtags"]:
                self.assertTrue(cp._numbers_ok(t.replace("_", " "), src), (cfg_path, t))


class GenerationTests(unittest.TestCase):
    def test_valid_model_output_used(self):
        calls = []
        def llm(msgs):
            calls.append(msgs)
            return GOOD
        pack = cp.generate_pack(CFG, llm_call=llm)
        self.assertEqual(pack["source"], "gemini")
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0]["content"], cp.owner_prompt())
        self.assertIn(NARR.split("\n")[1], calls[0][1]["content"])

    def test_retry_once_then_success(self):
        outs = iter(["no format here", GOOD])
        calls = []
        def llm(msgs):
            calls.append(msgs)
            return next(outs)
        pack = cp.generate_pack(CFG, llm_call=llm)
        self.assertEqual(pack["source"], "gemini")
        self.assertEqual(len(calls), 2)

    def test_two_failures_then_fallback(self):
        calls = []
        def llm(msgs):
            calls.append(msgs)
            return "TITLE:\n7 خطوات\n\nCAPTION:\nنص\n\nHASHTAGS:\n#أ"
        pack = cp.generate_pack(CFG, llm_call=llm)
        self.assertEqual(pack["source"], "fallback")
        self.assertEqual(len(calls), 2)

    def test_exception_then_fallback(self):
        def llm(msgs):
            raise RuntimeError("boom")
        pack = cp.generate_pack(CFG, llm_call=llm)
        self.assertEqual(pack["source"], "fallback")

    def test_repeated_recent_title_rejected(self):
        pack = cp.generate_pack(CFG, llm_call=lambda m: GOOD, recent_titles=["لماذا تنسى ما تقرأه بعد أيام؟"])
        self.assertEqual(pack["source"], "fallback")
        self.assertNotEqual(pack["title"], "لماذا تنسى ما تقرأه بعد أيام؟")

    def test_fallback_varies_between_topics(self):
        titles = set()
        for cfg_path in sorted(Path("configs").glob("*.json")):
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            titles.add(cp.fallback_pack(cp.topic_of(cfg), cp.narration_of(cfg))["title"])
        self.assertGreaterEqual(len(titles), 6)

    def test_format_exact(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "caption.txt"
            pub = cp.write_pack_for_config(CFG, out, llm_call=lambda m: GOOD)
            text = out.read_text(encoding="utf-8")
            self.assertEqual(text, GOOD)
            self.assertRegex(text, r"^TITLE:\n.+\n\nCAPTION:\n[\s\S]+\n\nHASHTAGS:\n#[^\n]+ #ReadersMix\n$")
            self.assertEqual(pub["publish_title"], "لماذا تنسى ما تقرأه بعد أيام؟")
            saved = json.loads((Path(d) / "publish.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["publish_pack"], text)

    def test_history_file_records_titles(self):
        with tempfile.TemporaryDirectory() as d:
            h = Path(d) / "hist.json"
            cp.write_pack_for_config(CFG, Path(d) / "caption.txt", history_path=h, llm_call=lambda m: GOOD)
            self.assertIn("لماذا تنسى ما تقرأه بعد أيام؟", cp.load_recent_titles(h))

    def test_owner_prompt_present(self):
        self.assertIn("#ReadersMix", cp.owner_prompt())
        self.assertTrue(cp.owner_prompt().startswith("أنت خبير في صناعة المحتوى القصير الفيروسي"))
        self.assertIn("أخرج النتيجة النهائية فقط", cp.owner_prompt())



class ReviewFixTests(unittest.TestCase):
    def assert_tags_ok(self, pack):
        tags = pack["hashtags"]
        self.assertTrue(7 <= len(tags) <= 10, tags)
        self.assertEqual(tags.count("#ReadersMix"), 1)
        self.assertEqual(len({cp._tag_key(t) for t in tags}), len(tags))
        weak = {"#كامل", "#تصنعه", "#تنسى", "#أيام", "#تقرأه", "#عزيزي", "#فعلت"}
        for tag in tags:
            self.assertTrue(tag.startswith("#"), tag)
            self.assertNotIn(tag, weak)
            if tag != "#ReadersMix":
                self.assertFalse(cp._tag_is_weak(tag), tag)

    def test_number_only_in_topic_is_rejected(self):
        narr = "اقرأ كل يوم لتكتسب معرفة جديدة من الكتب."
        topic = "7 عادات للقراءة"
        base = {
            "title": "7 عادات للقراءة",
            "caption": "",
            "hashtags_text": "#قراءة #كتب #معرفة #ثقافة #عادات #تعلم #ReadersMix",
            "prose": False,
        }
        title_case = dict(base, caption="ما الكتاب الذي تقرؤه الآن؟")
        pack, errs = cp.validate_pack(title_case, narr, topic)
        self.assertIsNone(pack)
        self.assertIn("unsupported number in title", errs)

        caption_case = dict(base, title="عادات القراءة", caption="هل تعرف 7 عادات للقراءة؟")
        pack, errs = cp.validate_pack(caption_case, narr, topic)
        self.assertIsNone(pack)
        self.assertIn("unsupported number in caption", errs)

        tag_case = dict(base, title="عادات القراءة", caption="ما الكتاب الذي تقرؤه الآن؟",
                        hashtags_text="#7_عادات #قراءة #كتب #معرفة #ثقافة #عادات #ReadersMix")
        pack, errs = cp.validate_pack(tag_case, narr, topic)
        self.assertEqual(errs, [])
        self.assertNotIn("#7_عادات", pack["hashtags"])

        cfg = {"title": topic, "scenes": [{"narr": narr}]}
        generated = cp.generate_pack(cfg, llm_call=lambda m: cp.format_pack({
            "title": "7 عادات للقراءة",
            "caption": "ما الكتاب الذي تقرؤه الآن؟",
            "hashtags": ["#قراءة", "#كتب", "#معرفة", "#ثقافة", "#عادات", "#تعلم", "#ReadersMix"],
        }))
        self.assertEqual(generated["source"], "fallback")
        self.assertNotIn("7", cp.format_pack(generated))

    def test_fallback_removes_topic_numbers_absent_from_narration(self):
        cases = [
            ("3 عادات صغيرة تغيّر حياتك", "ابدأ بخطوة صغيرة كل صباح واجعلها عادة."),
            ("٣ خرافات عن النجاح", "النجاح تصنعه المثابرة."),
            ("ثلاث خرافات عن النجاح", "النجاح تصنعه المثابرة."),
            ("5 خطوات لتوفير 50% من المال", "وفر جزءًا من راتبك."),
            ("10", "القراءة توسّع المعرفة."),
        ]
        for topic, narr in cases:
            with self.subTest(topic=topic):
                pack = cp.fallback_pack(topic, narr)
                for field in (pack["title"], pack["caption"], " ".join(x.replace("_", " ") for x in pack["hashtags"])):
                    self.assertTrue(cp._numbers_ok(field, narr), (topic, field))
                    self.assertFalse(any(ch.isnumeric() for ch in field), (topic, field))
                self.assert_tags_ok(pack)

    def test_fallback_keeps_number_supported_by_narration(self):
        pack = cp.fallback_pack("اقرأ 10 دقائق", "اقرأ 10 دقائق يوميًا من الكتب.")
        self.assertIn("10", pack["title"])

    def test_very_short_narration_has_enough_hashtags(self):
        for topic, narr in [("", "اقرأ."), ("القراءة", "اقرأ."), ("", ""), ("", "نعم")]:
            with self.subTest(topic=topic, narr=narr):
                pack = cp.fallback_pack(topic, narr)
                self.assert_tags_ok(pack)
        self.assertIn("#قراءة", cp.fallback_pack("", "اقرأ.")["hashtags"])

    def test_latin_only_narration_has_enough_hashtags(self):
        pack = cp.fallback_pack("Reading books", "Reading books opens new perspectives.")
        self.assert_tags_ok(pack)
        self.assertIn("#كتب", pack["hashtags"])
        self.assert_tags_ok(cp.fallback_pack("", "Something completely different."))

    def test_unknown_category_has_enough_generic_hashtags(self):
        narr = "هذا أمر يحدث هكذا."
        self.assertEqual(cp.categories_for("", narr), [])
        pack = cp.fallback_pack("", narr)
        self.assert_tags_ok(pack)
        self.assertIn("#محتوى_عربي", pack["hashtags"])

    def test_category_pools_follow_topic(self):
        money = cp.fallback_pack("ادخار المال", "ضع جزءًا من راتبك جانبًا.")["hashtags"]
        self.assertIn("#ادخار", money)
        self.assertNotIn("#كتب", money)
        psych = cp.fallback_pack("القلق", "القلق شعور يعرفه كثير من الناس.")["hashtags"]
        self.assertIn("#علم_النفس", psych)

    def test_fallback_drops_weak_verbs_and_pronoun_words(self):
        narr = "هل تنسى ما تقرأه بعد أيام؟ النجاح تصنعه المثابرة بالكامل. فعلت فعلها يكتبون."
        pack = cp.fallback_pack("لماذا تنسى ما تقرأه بعد أيام؟", narr)
        self.assert_tags_ok(pack)
        for tag in ["#فعلت", "#فعلها", "#يكتبون", "#بالكامل"]:
            self.assertNotIn(tag, pack["hashtags"])
        self.assertIn("#نجاح", pack["hashtags"])

    def test_fallback_titles_are_neutral_for_plural_topics(self):
        for topic, narr in [
            ("عادات صغيرة", "العادات الصغيرة تغيّر حياتك."),
            ("خرافات عن النجاح", "النجاح تصنعه المثابرة."),
            ("لماذا تنسى؟", "القراءة الإيجابية تساعدك."),
        ]:
            recent = []
            for _ in range(3):
                pack = cp.fallback_pack(topic, narr, recent_titles=recent)
                title = pack["title"]
                self.assertNotIn("عنه", title)
                self.assertNotIn("فعلًا", title)
                recent.append(title)
            self.assertEqual(len(set(recent)), 3, recent)

    def test_validated_model_pack_fills_short_hashtags(self):
        raw = "TITLE:\nعالم جميل\n\nCAPTION:\nهل فكرت في هذا؟\n\nHASHTAGS:\n#عالم"
        pack, errs = cp.validate_pack(cp.parse_pack(raw), "xyz", "")
        self.assertEqual(errs, [])
        self.assert_tags_ok(pack)


if __name__ == "__main__":
    unittest.main()
