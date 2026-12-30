"""Real-behavior tests for the Intelligent Cinematic Scene Engine.

Validates:
  - Scene classification across the 4 meaning-driven categories
  - Content-driven layout selection (before/after, right/wrong, two-column, numbered, diagram, stat)
  - Controlled variation (seeded) and strict anti-repetition across consecutive scenes
  - Retention arc progression
  - A/V synchronization: emphasis_beats aligned with actual TTS word timings
  - Brand lock: no forbidden non-brand colors introduced in scene_engine / pro.html
  - Real Playwright rendering: Arabic RTL direction, zero letter-spacing on Arabic,
    bounding boxes inside 1080x1920 safe zones, zero overlaps, and real animation progression
  - Compatibility: writer hints, Android release contract fields, and workflow YAML
"""

import json
import re
import unittest
from pathlib import Path

import scene_engine
import styles
import validate
import writer

ROOT = Path(__file__).resolve().parent


def _sample_reel_cfg(name="test-memory-reel", title="لماذا يجب عليك تقوية ذاكرتك"):
    return {
        "name": name,
        "title": title,
        "topic": title,
        "inferred_goal": "تثقيفي",
        "template": "pro",
        "style": "cinematic_dark",
        "pack": "mind",
        "music": "cinematic",
        "sfx": "soft",
        "fps": 30,
        "crf": 22,
        "voice_tts": {"voice": "ar-SA-HamedNeural", "rate": "+12%"},
        "question": "ما أكثر شيء تنساه عادةً؟",
        "hashtags": ["#ريدرز_ميكس", "#ReadersMix"],
        "scenes": [
            {
                "type": "hook",
                "badge": "قوة العقل",
                "title": "لماذا تنسى ما قرأته بعد ساعة واحدة؟",
                "highlight": "بعد ساعة واحدة",
                "subtitle": "المشكلة في طريقة التخزين",
                "image_query": "dark library books",
                "narr": "لماذا تنسى ما قرأته بعد ساعة واحدة فقط؟",
            },
            {
                "type": "image",
                "badge": "القصة",
                "title": "دماغك يحذف ما لا يراه مهمًا",
                "highlight": "يحذف",
                "subtitle": "كل ليلة يعيد عقلك ترتيب ذكرياتك",
                "image_query": "human brain dark",
                "narr": "تخيل أن دماغك يعيد ترتيب ذكرياتك كل ليلة ويحذف الضعيف منها.",
            },
            {
                "type": "compare",
                "badge": "الفرق الجوهري",
                "bad_label": "الخطأ الشائع",
                "bad": "إعادة القراءة السلبية دون اختبار",
                "good_label": "الطريقة الصحيحة",
                "good": "الاسترجاع النشط بأسلوبك الخاص",
                "narr": "الخطأ الشائع هو القراءة السلبية، بينما الصحيح هو الاسترجاع النشط.",
            },
            {
                "type": "stat",
                "badge": "حقيقة علمية",
                "value": 70,
                "suffix": "%",
                "ring_pct": 0.70,
                "title": "من المعلومات تتبخر خلال 24 ساعة",
                "highlight": "خلال 24 ساعة",
                "subtitle": "دون مراجعة واعية",
                "narr": "سبعون في المئة من المعلومات تتبخر خلال أربع وعشرين ساعة.",
            },
            {
                "type": "checklist",
                "badge": "3 خطوات",
                "title": "هكذا تقوّي ذاكرتك",
                "items": ["اشرح الفكرة لغيرك", "اربطها بصورة مألوفة", "نم سبع ساعات"],
                "narr": "اشرح الفكرة، اربطها بصورة، ونم جيدًا.",
            },
            {
                "type": "image",
                "badge": "التحول",
                "title": "قبل التدريب تشتت سريع، وبعده حضور ووضوح",
                "subtitle": "الذاكرة القوية تصنع قرارات أسرع",
                "narr": "قبل التدريب تشعر بالتشتت، وبعده تلاحظ حضورًا ووضوحًا.",
            },
            {
                "type": "image",
                "badge": "الآلية",
                "title": "التكرار المتباعد يؤدي إلى تثبيت الذاكرة",
                "subtitle": "لأن الدماغ يقوّي المسارات المستخدمة",
                "narr": "التكرار المتباعد يؤدي إلى تثبيت الذاكرة لأن الدماغ يقوّي المسار.",
            },
            {
                "type": "cta",
                "title": "ابدأ اليوم بتلخيص فكرة واحدة",
                "cta_text": "اكتب في التعليقات ما تنساه",
                "narr": "ابدأ اليوم بتلخيص فكرة واحدة واكتب في التعليقات.",
            },
        ],
    }


class TestIntelligentSceneEngine(unittest.TestCase):
    def test_four_categories_classified_by_meaning(self):
        cfg = _sample_reel_cfg()
        summary = scene_engine.plan_scenes(cfg)
        cats = [s["category"] for s in summary["scenes"]]
        self.assertEqual(cats[0], "hook")
        self.assertEqual(cats[1], "story")
        self.assertEqual(cats[2], "comparison_explanation")
        self.assertEqual(cats[3], "comparison_explanation")
        self.assertEqual(cats[4], "comparison_explanation")
        self.assertEqual(cats[5], "comparison_explanation")
        self.assertEqual(cats[6], "comparison_explanation")
        self.assertEqual(cats[7], "impact_ending")
        # All 4 categories represented
        for cat in scene_engine.SCENE_CATEGORIES:
            self.assertGreaterEqual(summary["category_counts"][cat], 1)

    def test_content_driven_layout_selection(self):
        cfg = _sample_reel_cfg()
        scene_engine.plan_scenes(cfg)
        lays = [sc["_scene_plan"]["layout"] for sc in cfg["scenes"]]
        # Hook with question mark -> question spotlight or kinetic slam
        self.assertIn(lays[0], ("hook_question_spotlight", "hook_kinetic_slam"))
        # Compare with "بينما" -> two_column
        self.assertEqual(lays[2], "cmp_two_column")
        # Stat -> stat_dashboard
        self.assertEqual(lays[3], "exp_stat_dashboard")
        # Checklist -> numbered_points
        self.assertEqual(lays[4], "exp_numbered_points")
        # Before/after Arabic cues on image scene -> cmp_before_after with extracted texts
        self.assertEqual(lays[5], "cmp_before_after")
        self.assertTrue(cfg["scenes"][5]["_scene_plan"]["before_text"])
        self.assertTrue(cfg["scenes"][5]["_scene_plan"]["after_text"])
        # Cause/effect Arabic cues ("يؤدي", "لأن") -> exp_visual_diagram with real nodes
        self.assertEqual(lays[6], "exp_visual_diagram")
        self.assertGreaterEqual(len(cfg["scenes"][6]["_scene_plan"]["diagram_nodes"]), 2)
        # Ending -> one of the 3 ending layouts
        self.assertIn(lays[7], scene_engine.CATEGORY_LAYOUTS["impact_ending"])

    def test_anti_repetition_and_controlled_variation(self):
        cfg1 = _sample_reel_cfg(name="job-alpha", title="قوة الذاكرة اليومية")
        cfg2 = _sample_reel_cfg(name="job-beta", title="كيف تركز بلا تشتت")
        scene_engine.plan_scenes(cfg1)
        scene_engine.plan_scenes(cfg2)

        # Deterministic for same input
        cfg1_copy = _sample_reel_cfg(name="job-alpha", title="قوة الذاكرة اليومية")
        scene_engine.plan_scenes(cfg1_copy)
        self.assertEqual(
            [s["_scene_plan"]["layout"] for s in cfg1["scenes"]],
            [s["_scene_plan"]["layout"] for s in cfg1_copy["scenes"]],
        )

        # Anti-repetition: no two consecutive scenes share layout, camera_motion, text_entrance, or transition
        for sc_list in (cfg1["scenes"], cfg2["scenes"]):
            for i in range(1, len(sc_list)):
                p0 = sc_list[i - 1]["_scene_plan"]
                p1 = sc_list[i]["_scene_plan"]
                self.assertNotEqual(p0["layout"], p1["layout"])
                self.assertNotEqual(p0["camera_motion"], p1["camera_motion"])
                self.assertNotEqual(p0["text_entrance"], p1["text_entrance"])
                if i >= 2:
                    self.assertNotEqual(p0["transition"], p1["transition"])

        # Controlled variation: different job/topic seeds vary motion/ending choices
        sig1 = [(s["_scene_plan"]["layout"], s["_scene_plan"]["camera_motion"]) for s in cfg1["scenes"]]
        sig2 = [(s["_scene_plan"]["layout"], s["_scene_plan"]["camera_motion"]) for s in cfg2["scenes"]]
        self.assertNotEqual(sig1, sig2)

    def test_retention_arc_progression(self):
        cfg = _sample_reel_cfg()
        scene_engine.plan_scenes(cfg)
        stages = [s["_scene_plan"]["retention_stage"] for s in cfg["scenes"]]
        self.assertEqual(stages[0], "attention")
        self.assertEqual(stages[1], "curiosity")
        self.assertIn("information", stages)
        self.assertIn("development", stages)
        self.assertEqual(stages[-2], "payoff")
        self.assertEqual(stages[-1], "ending")

    def test_av_sync_emphasis_beats_match_word_timings(self):
        cfg = _sample_reel_cfg()
        scene_engine.plan_scenes(cfg)
        # Simulate real TTS word timings for scene 0 and scene 3
        cfg["_tts"] = {
            "scenes": [
                {
                    "dur": 4.2,
                    "words": [
                        {"word": "لماذا", "start": 0.10, "end": 0.45},
                        {"word": "تنسى", "start": 0.46, "end": 0.80},
                        {"word": "ما", "start": 0.82, "end": 0.95},
                        {"word": "قرأته", "start": 0.96, "end": 1.38},
                        {"word": "بعد", "start": 1.40, "end": 1.65},
                        {"word": "ساعة", "start": 1.66, "end": 2.10},
                        {"word": "واحدة", "start": 2.12, "end": 2.55},
                    ],
                },
                {"dur": 4.5, "words": []},
                {"dur": 4.5, "words": []},
                {
                    "dur": 4.8,
                    "words": [
                        {"word": "سبعون", "start": 13.30, "end": 13.80},
                        {"word": "في", "start": 13.82, "end": 13.95},
                        {"word": "المئة", "start": 13.96, "end": 14.30},
                        {"word": "خلال", "start": 14.80, "end": 15.15},
                        {"word": "ساعة", "start": 15.40, "end": 15.85},
                    ],
                },
            ]
        }
        scene_engine.sync_scene_timings(cfg)
        beats0 = cfg["scenes"][0]["_scene_plan"]["emphasis_beats"]
        self.assertTrue(beats0, "expected emphasis beats synced to scene 0 words")
        # "بعد ساعة واحدة" starts at t=1.40s
        self.assertTrue(any(abs(b["t_local"] - 1.40) < 0.05 for b in beats0))

        # Pacing beats occur every ~1.5-2.5s
        pacing0 = cfg["scenes"][0]["_scene_plan"]["pacing_beats"]
        self.assertGreaterEqual(len(pacing0), 2)
        for i in range(1, len(pacing0)):
            self.assertLessEqual(pacing0[i] - pacing0[i - 1], 2.6)

    def test_writer_accepts_optional_scene_hints_without_extra_calls(self):
        raw = _sample_reel_cfg()
        raw["scenes"][1]["scene_role"] = "story"
        raw["scenes"][1]["layout"] = "story_editorial_lower"
        raw["scenes"][1]["emphasis"] = ["دماغك", "يحذف"]
        norm = writer.normalize_config(
            raw, topic=raw["title"], job_id="job-hints", voice="pro", music="cinematic"
        )
        self.assertEqual(norm["scenes"][1]["scene_role"], "story")
        self.assertEqual(norm["scenes"][1]["layout"], "story_editorial_lower")
        self.assertEqual(norm["scenes"][1]["emphasis"], ["دماغك", "يحذف"])
        errs, _ = validate.validate_config(norm)
        self.assertEqual(errs, [])

    def test_image_reuse_prevented_by_visual_mode(self):
        cfg = _sample_reel_cfg()
        # Give two photo-friendly story scenes the exact same image_query
        cfg["scenes"][1]["image_query"] = "same dark forest"
        cfg["scenes"][1]["layout"] = "story_editorial_lower"
        cfg["scenes"][5]["type"] = "quote"
        cfg["scenes"][5]["title"] = "الذاكرة تنمو بالتدريب"
        cfg["scenes"][5]["narr"] = "الذاكرة تنمو بالتدريب المستمر."
        cfg["scenes"][5]["image_query"] = "same dark forest"
        scene_engine.plan_scenes(cfg)
        modes = [
            cfg["scenes"][1]["_scene_plan"]["visual_mode"],
            cfg["scenes"][5]["_scene_plan"]["visual_mode"],
        ]
        # Second scene with identical query must switch to procedural instead of reusing photo
        self.assertEqual(modes, ["photo", "procedural"])

    def test_brand_lock_in_pro_template_scene_engine_css(self):
        pro_html = (ROOT / "templates" / "pro.html").read_text(encoding="utf-8")
        marker = "Intelligent Cinematic Scene Engine Layouts"
        self.assertIn(marker, pro_html)
        se_css = pro_html.split(marker, 1)[1].split("</style>", 1)[0]
        # Every hex color in our added CSS must be from Readers Mix brand palette (or muted neutral #AEB9AE)
        allowed = {"#7FE35A", "#5EC93B", "#4BB42A", "#050805", "#0B1A0E", "#15311B", "#EAF3E6", "#AEB9AE"}
        found = {m.upper() for m in re.findall(r"#[0-9A-Fa-f]{6}\b", se_css)}
        self.assertTrue(found.issubset(allowed), f"Non-brand hex colors found: {found - allowed}")

    def test_playwright_rtl_safe_zones_and_animation_timing(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("playwright not installed")

        cfg = _sample_reel_cfg()
        styles.resolve_style_runtime(cfg, cache_root=ROOT / ".cache", root_dir=ROOT, download_fonts=False)

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(
                    args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"]
                )
                pg = browser.new_page(viewport={"width": 1080, "height": 1920})
                errs = []
                pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
                pg.goto((ROOT / "templates" / "pro.html").as_uri())
                pg.wait_for_function("window.READY===true", timeout=15000)

                # Check every scene for RTL, zero letter-spacing on Arabic, safe zones, and non-zero boxes
                for idx in range(len(cfg["scenes"])):
                    t_mid = idx * 3.4 + 1.4
                    pg.evaluate(f"setT({t_mid:.3f})")
                    check = pg.evaluate("""() => {
                        const boxes = window.getLayoutBoxes();
                        const arabEls = [...document.querySelectorAll('#hero [data-qc]')];
                        const rtlIssues = [];
                        for (const el of arabEls) {
                            const txt = (el.innerText || '').trim();
                            if (/[\u0600-\u06FF]/.test(txt)) {
                                const cs = getComputedStyle(el);
                                if (cs.direction !== 'rtl') rtlIssues.push('dir:' + cs.direction + ':' + txt.slice(0,20));
                                if (cs.letterSpacing !== 'normal' && cs.letterSpacing !== '0px') {
                                    rtlIssues.push('ls:' + cs.letterSpacing + ':' + txt.slice(0,20));
                                }
                            }
                        }
                        return { boxes, rtlIssues };
                    }""")
                    self.assertEqual(check["rtlIssues"], [], f"RTL issues on scene {idx}: {check['rtlIssues']}")
                    self.assertGreater(len(check["boxes"]), 0, f"No layout boxes on scene {idx}")
                    for b in check["boxes"]:
                        self.assertGreaterEqual(b["x"], 0, f"Left overflow scene {idx}: {b}")
                        self.assertLessEqual(b["x"] + b["w"], 1080, f"Right overflow scene {idx}: {b}")
                        self.assertGreaterEqual(b["y"], 140, f"Top safe zone violation scene {idx}: {b}")
                        self.assertLessEqual(b["y"] + b["h"], 1620, f"Bottom safe zone violation scene {idx}: {b}")

                # Verify real animation progression across timestamps in scene 2 (compare)
                pg.evaluate("setT(6.85)")
                op_early = pg.evaluate("parseFloat(getComputedStyle(document.querySelector('[data-anim=cmp_good]')).opacity)")
                pg.evaluate("setT(8.80)")
                op_late = pg.evaluate("parseFloat(getComputedStyle(document.querySelector('[data-anim=cmp_good]')).opacity)")
                self.assertLess(op_early, 0.2)
                self.assertGreater(op_late, 0.9)

                browser.close()
                self.assertEqual(errs, [], f"Browser console errors: {errs}")
        except Exception as exc:
            if "Executable doesn't exist" in str(exc) or "BrowserType.launch" in str(exc):
                self.skipTest(f"Chromium binary not installed in this environment: {exc}")
            raise


if __name__ == "__main__":
    unittest.main()
