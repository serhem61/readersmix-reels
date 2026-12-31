"""Unit tests for Readers Mix visual style packs, auto-selection, randomness, validation, and writer integration."""
import shutil
import unittest

import media
import styles
import validate
import writer
from PIL import Image


class TestStylePacks(unittest.TestCase):
    def test_at_least_six_distinct_style_packs(self):
        self.assertGreaterEqual(len(styles.STYLE_PACKS), 6)
        self.assertEqual(len(styles.STYLE_ORDER), len(styles.STYLE_PACKS))
        display_fonts = {p["display_font"] for p in styles.STYLE_PACKS.values()}
        bgs = {p["bg"] for p in styles.STYLE_PACKS.values()}
        hooks = {p["hook_variant"] for p in styles.STYLE_PACKS.values()}
        ctas = {p["cta_variant"] for p in styles.STYLE_PACKS.values()}
        self.assertEqual(len(display_fonts), len(styles.STYLE_PACKS))
        # Brand lock: every style shares the same brand background (variation is design, not hue)
        self.assertEqual(bgs, {styles.BRAND_COLORS["bg_deep"]})
        self.assertEqual(len(hooks), len(styles.STYLE_PACKS))
        self.assertEqual(len(ctas), len(styles.STYLE_PACKS))
        for sid, pack in styles.STYLE_PACKS.items():
            self.assertIn(pack["suggested_music"], validate.MUSIC_MODES)
            self.assertTrue(pack["name_ar"].strip())
            self.assertEqual([a["accent"] for a in pack["accents"]], [styles.BRAND_COLORS["green"]])
            self.assertGreaterEqual(len(pack["scene_layouts"]), 3)

    def test_normalize_style_aliases(self):
        self.assertEqual(styles.normalize_style(None), "auto")
        self.assertEqual(styles.normalize_style("تلقائي"), "auto")
        self.assertEqual(styles.normalize_style("سينمائي داكن"), "cinematic_dark")
        self.assertEqual(styles.normalize_style("bold-kinetic"), "bold_kinetic")
        self.assertEqual(styles.normalize_style("تحريري هادئ"), "minimal_editorial")
        self.assertEqual(styles.normalize_style("قصصي مقسّم"), "split_story")
        self.assertEqual(styles.normalize_style("بطاقات ودفتر"), "notebook_card")
        self.assertEqual(styles.normalize_style("أخبار وتقنية"), "news_tech")

    def test_auto_select_style_by_topic_and_goal(self):
        self.assertEqual(
            styles.select_style(topic="أسرار علم النفس والفراسة الغامضة", goal="auto"),
            "cinematic_dark",
        )
        self.assertEqual(
            styles.select_style(topic="5 نصائح وعادات لرفع الإنتاجية والانضباط", goal="tips"),
            "bold_kinetic",
        )
        self.assertEqual(
            styles.select_style(topic="ملخص كتاب وحكمة فلسفية في الهدوء", goal="book"),
            "minimal_editorial",
        )
        self.assertEqual(
            styles.select_style(topic="مقارنة: الفرق بين الناجح والفاشل قبل وبعد", goal="comparison"),
            "split_story",
        )
        self.assertEqual(
            styles.select_style(topic="كيف تتعلم وتذاكر أي مهارة بملخص منظم", goal="educational"),
            "notebook_card",
        )
        self.assertEqual(
            styles.select_style(topic="خرافة الذكاء الاصطناعي ومستقبل التقنية", goal="myth"),
            "news_tech",
        )
        # Explicit request overrides auto heuristics
        self.assertEqual(
            styles.select_style(topic="أسرار علم النفس", requested="minimal_editorial"),
            "minimal_editorial",
        )

    def test_controlled_randomness_and_scene_layout_variation(self):
        base_scenes = [
            {"type": "hook", "title": "عنوان", "narr": "نص"},
            {"type": "image", "title": "مشهد 1", "narr": "نص"},
            {"type": "image", "title": "مشهد 2", "narr": "نص"},
            {"type": "image", "title": "مشهد 3", "narr": "نص"},
            {"type": "cta", "title": "خاتمة", "narr": "نص"},
        ]
        # Deterministic with explicit style_seed
        cfg_a = {"name": "r1", "template": "pro", "style": "bold_kinetic", "style_seed": "fixed-42", "scenes": [dict(s) for s in base_scenes]}
        cfg_b = {"name": "r1", "template": "pro", "style": "bold_kinetic", "style_seed": "fixed-42", "scenes": [dict(s) for s in base_scenes]}
        st_a = styles.resolve_style_runtime(cfg_a, download_fonts=False)
        st_b = styles.resolve_style_runtime(cfg_b, download_fonts=False)
        self.assertEqual(st_a["accent"], st_b["accent"])
        self.assertEqual(st_a["transitions"], st_b["transitions"])
        self.assertEqual(st_a["scene_layouts"], st_b["scene_layouts"])

        # Consecutive scenes must not repeat the same layout
        layouts = st_a["scene_layouts"]
        for i in range(1, len(layouts)):
            self.assertNotEqual(layouts[i], layouts[i - 1])

        # Brand lock: accent never varies; design variation (caption anim / transitions) still does
        seen_accents, seen_caps, seen_trs = set(), set(), set()
        for k in range(12):
            cfg_k = {"name": f"r-{k}", "template": "pro", "style": "bold_kinetic", "style_seed": f"seed-{k}", "scenes": [dict(s) for s in base_scenes]}
            st_k = styles.resolve_style_runtime(cfg_k, download_fonts=False)
            seen_accents.add(st_k["accent"])
            seen_caps.add(st_k["caption_anim"])
            seen_trs.add(tuple(st_k["transitions"]))
        self.assertEqual(seen_accents, {"#7FE35A"})
        self.assertGreaterEqual(len(seen_caps) + len(seen_trs), 3)

    def test_validate_config_accepts_valid_and_rejects_invalid_style(self):
        good_cfg = {
            "name": "style-val",
            "template": "pro",
            "style": "split_story",
            "scenes": [
                {"type": "hook", "title": "عنوان", "narr": "كلام"},
                {"type": "cta", "title": "تابعنا", "narr": "كلام"},
            ],
        }
        errs, _ = validate.validate_config(good_cfg)
        self.assertEqual(errs, [])

        bad_cfg = dict(good_cfg, style="nonexistent_style_xyz")
        errs_bad, _ = validate.validate_config(bad_cfg)
        self.assertTrue(any("style" in e for e in errs_bad))

    def test_writer_normalize_config_style_and_music_pairing(self):
        raw = {
            "title": "خرافة الذكاء الاصطناعي",
            "inferred_goal": "خرافة وحقيقة",
            "pack": "money",
            "scenes": [
                {"type": "hook", "title": "خرافة شائعة", "highlight": "خرافة", "narr": "جملة قصيرة"},
                {"type": "image", "title": "الحقيقة الكاملة", "highlight": "الحقيقة", "narr": "جملة أخرى مفيدة"},
                {"type": "cta", "title": "ما رأيك؟", "highlight": "رأيك", "cta_text": "تابعنا", "narr": "تابع ريدرز ميكس"},
            ],
        }
        # Auto selects news_tech and pairs music="auto" -> tension
        cfg_auto = writer.normalize_config(
            raw, topic="خرافة الذكاء الاصطناعي", job_id="t1", voice="pro", music="auto", style="auto", goal="myth"
        )
        self.assertEqual(cfg_auto["style"], "news_tech")
        self.assertEqual(cfg_auto["music"], "tension")

        # Explicit style overrides LLM & heuristic
        cfg_exp = writer.normalize_config(
            dict(raw, style="bold_kinetic"),
            topic="خرافة الذكاء الاصطناعي",
            job_id="t2",
            voice="pro",
            music="auto",
            style="minimal_editorial",
            goal="myth",
        )
        self.assertEqual(cfg_exp["style"], "minimal_editorial")
        self.assertEqual(cfg_exp["music"], "ambient")

    def test_media_grade_profiles_all_styles(self):
        im = Image.new("RGB", (400, 400), (110, 130, 145))
        for sid, pack in styles.STYLE_PACKS.items():
            graded = media._grade_image(im, target_w=120, target_h=213, seed_text=sid, grade_mode=pack["media_grade"])
            self.assertEqual(graded.size, (120, 213))


    def test_animated_characters_style_and_fallback(self):
        self.assertIn("animated_characters", styles.STYLE_PACKS)
        self.assertEqual(styles.normalize_style("رسوم متحركة"), "animated_characters")
        self.assertEqual(styles.normalize_style("cartoon"), "animated_characters")
        self.assertEqual(
            styles.select_style(topic="أنا وأهدافي في بداية كل سنة موقف مضحك", goal="auto"),
            "animated_characters",
        )
        # Missing/malformed animation falls back to a valid animated mini-scene
        fb = styles.normalize_scene_animation({"type": "hook", "title": "تجربة"}, scene_idx=0)
        self.assertIn(fb["bg"], styles.VALID_ANIM_BGS)
        self.assertGreaterEqual(len(fb["characters"]), 1)
        self.assertGreaterEqual(len(fb["actions"]), 1)

        # Bad LLM values are clamped & normalized safely
        messy = {
            "type": "image",
            "animation": {
                "bg": "unknown_planet",
                "characters": [{"id": "c1", "kind": "alien", "label": "بطل", "x": 99.0, "facing": "left"}],
                "actions": [{"char": "missing_id", "action": "teleport", "start": -5, "end": 50, "expr": "weird"}],
                "props": [{"kind": "laser", "text": "مرحبا", "x": -1, "y": 5, "start": 0.2, "end": 0.8}],
            },
        }
        norm = styles.normalize_scene_animation(messy, scene_idx=1)
        self.assertEqual(norm["bg"], "forest")
        self.assertEqual(norm["characters"][0]["kind"], "skeleton")
        self.assertLessEqual(norm["characters"][0]["x"], 0.86)
        self.assertEqual(norm["characters"][0]["facing"], -1)
        self.assertEqual(norm["actions"][0]["char"], "c1")
        self.assertEqual(norm["actions"][0]["action"], "idle")
        self.assertEqual(norm["props"][0]["kind"], "icon")



    def test_brand_palette_locked_for_all_seven_styles(self):
        self.assertEqual(len(styles.STYLE_PACKS), 7)
        self.assertEqual(styles.BRAND_COLORS["green"], "#7FE35A")
        self.assertEqual(styles.BRAND_COLORS["bg_deep"], "#050805")
        self.assertEqual(styles.BRAND_COLORS["bg_mid"], "#0B1A0E")
        self.assertEqual(styles.BRAND_COLORS["chalk"], "#EAF3E6")
        for sid in styles.STYLE_ORDER:
            cfg = {"name": "brand-" + sid, "template": "pro", "style": sid, "style_seed": "x",
                   "scenes": [{"type": "hook", "title": "عنوان", "narr": "نص"}]}
            st = styles.resolve_style_runtime(cfg, download_fonts=False)
            self.assertEqual(st["accent"], "#7FE35A")
            self.assertEqual(st["bg"], "#050805")
            self.assertEqual(st["theme"], "dark")
            self.assertEqual(st["media_grade"], "emerald")

    def test_topic_motifs_library_and_assignment(self):
        self.assertGreaterEqual(len(styles.MOTIF_IDS), 30)
        js = open("templates/motifs.js", encoding="utf-8").read()
        for mid in styles.MOTIF_IDS:
            self.assertIn(mid + ":", js)
        self.assertEqual(styles.pick_motif("لماذا تنسى ما تقرأ"), "memory")
        self.assertEqual(styles.pick_motif("كيف تدخر المال وتستثمر"), "money")
        cfg = {"name": "m", "template": "pro", "style": "cinematic_dark", "title": "أهداف السنة",
               "scenes": [
                   {"type": "hook", "title": "أنا وأهدافي", "narr": "نص"},
                   {"type": "stat", "title": "رقم", "value": 3, "narr": "نص"},
                   {"type": "image", "title": "فكرة", "motif": "not_a_motif", "narr": "نص"},
                   {"type": "image", "title": "كتاب", "motif": "book", "graphic": "bars", "narr": "نص"},
               ]}
        styles.resolve_style_runtime(cfg, download_fonts=False)
        self.assertEqual(cfg["scenes"][0]["_motif"], "target")
        self.assertIn(cfg["scenes"][1]["_infographic"], ("ring", "counter"))
        self.assertIn(cfg["scenes"][2]["_motif"], styles.MOTIF_IDS)
        self.assertEqual(cfg["scenes"][3]["_motif"], "book")
        self.assertEqual(cfg["scenes"][3]["_infographic"], "bars")



    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is required to decode narration audio")
    def test_brand_signature_mascot_and_audio(self):
        import tempfile, wave
        from pathlib import Path
        import numpy as np
        import audio
        # 1. Mascot removed everywhere: not an allowed animated character, never shown per scene
        self.assertNotIn("mascot", styles.VALID_ANIM_CHARS)
        cfg = {
            "template": "pro",
            "title": "لماذا تنسى ما تقرأ",
            "scenes": [
                {"type": "hook", "title": "لماذا تنسى ما تقرأ؟", "narr": "سؤال مهم"},
                {"type": "stat", "value": 70, "suffix": "%", "title": "نسبة النسيان", "narr": "ننسى سبعين بالمئة", "mascot": {"expr": "shocked", "gesture": "point", "show": True}},
                {"type": "image", "title": "لخّص ما قرأت", "narr": "اكتب ملخصا", "mascot": "off"},
                {"type": "cta", "title": "جرّبها اليوم", "cta_text": "تابعنا للمزيد", "narr": "تابعنا للمزيد"},
            ],
        }
        cfg["style"] = "auto"
        styles.resolve_style_runtime(cfg)
        m0 = cfg["scenes"][0]["_mascot"]
        m1 = cfg["scenes"][1]["_mascot"]
        m2 = cfg["scenes"][2]["_mascot"]
        m3 = cfg["scenes"][3]["_mascot"]
        self.assertFalse(m0["show"])
        self.assertIn(m0["expr"], styles.VALID_MASCOT_EXPRS)
        self.assertIn(m0["gesture"], styles.VALID_MASCOT_GESTURES)
        self.assertEqual((m1["show"], m1["expr"], m1["gesture"]), (False, "shocked", "point"))
        self.assertFalse(m2["show"])
        self.assertEqual((m3["show"], m3["expr"], m3["gesture"]), (False, "happy", "celebrate"))

        # 2. Synthesized 3-note sonic logo in audio.Mixer.pro
        m = audio.Mixer("mind", 2.0)
        m.pro([{"k": "sonic_logo", "t": 0.02}], 1.8)
        self.assertGreater(float(np.abs(m.out[: int(0.8 * audio.SR)]).max()), 0.05)

        # 3. Precomputed voice amplitude envelope
        with tempfile.TemporaryDirectory() as td:
            wp = Path(td) / "v.wav"
            sr = 16000
            tt = np.linspace(0, 1.0, sr, endpoint=False)
            sig = (np.sin(2 * np.pi * 220 * tt) * (tt > 0.3) * 0.5 * 32767).astype("<i2")
            with wave.open(str(wp), "wb") as wf:
                wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
                wf.writeframes(sig.tobytes())
            env = audio.compute_voice_envelope(wp, fps=30)
            self.assertGreaterEqual(len(env), 28)
            self.assertTrue(all(0.0 <= x <= 1.0 for x in env))
            self.assertLess(env[1], 0.1)
            self.assertGreater(env[20], 0.5)

        # 3b. animated_characters never keeps a mascot character, even if the writer asked for one
        anim = {"template": "pro", "style": "animated_characters", "title": "قصة", "scenes": [
            {"type": "hook", "title": "قصة", "narr": "قصة"},
            {"type": "image", "title": "فكرة", "narr": "فكرة", "animation": {"bg": "room", "characters": [{"id": "c1", "kind": "mascot"}, {"id": "c2", "kind": "cat"}]}},
        ]}
        styles.resolve_style_runtime(anim, download_fonts=False)
        for sc in anim["scenes"]:
            kinds = [c["kind"] for c in sc["animation"]["characters"]]
            self.assertNotIn("mascot", kinds)
        self.assertIn("cat", [c["kind"] for c in anim["scenes"][1]["animation"]["characters"]])
        pro_src = Path("templates/pro.html").read_text(encoding="utf-8")
        self.assertNotIn("drawMascot", pro_src)
        anim_src = Path("templates/anim_engine.js").read_text(encoding="utf-8")
        self.assertIn('if (kind === "mascot") kind = "man";', anim_src)

        # 4. Template & mascot.js wiring
        mascot_js = Path("templates/mascot.js").read_text(encoding="utf-8")
        pro_html = Path("templates/pro.html").read_text(encoding="utf-8")
        for tok in ("drawMascot", "drawSignalIntro", "drawVoiceWaves"):
            self.assertIn(tok, mascot_js)
        for tok in ("mascot.js", "sig-canvas", "sonic_logo", "cta-unified"):
            self.assertIn(tok, pro_html)


if __name__ == "__main__":
    unittest.main()
