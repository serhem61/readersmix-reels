"""Real-behavior tests for the pro-style concept motion-graphics upgrade.

Covers:
  - Meaning -> concept mapping for all 11 concept layouts, step series, hint validation,
    controlled anti-repetition and plan summaries
  - Bundled icon set (Lucide ISC): every icon referenced by the concept layer exists
  - Concept layer static structure: all 11 concepts have a DOM builder and a tick branch
  - New procedural SFX kinds synthesize real audio without clipping or NaNs
  - Real Playwright render of all 11 concepts: DOM present, no console errors, Arabic RTL
    with zero letter-spacing, no duplicate data-qc anchors, safe zones, top karaoke caption
    with active word, and real time-driven state changes (compare reveal, checklist ticks,
    step podium active state, simulated follow click)
"""

import json
import random
import re
import unittest
from pathlib import Path

import numpy as np

import audio
import scene_engine
import styles
import tts

ROOT = Path(__file__).resolve().parent
CONCEPTS = [
    "hook_collision", "phone_mockup", "counter_flip", "steps_podium", "glass_cards",
    "stamp_wrong", "progress_ring", "checklist", "compare_split", "cta_follow", "icon_glyph",
]


def _pick(sc, category="comparison_explanation", layout="exp_keyword_spotlight", prev="",
          rng=None, idx=1, total=7, step_total=0):
    return scene_engine.select_concept(sc, category, layout, prev, rng or random.Random(7), idx, total, step_total)


def _concept_fixture_cfg():
    """One scene per concept, each requesting it via a validated writer hint."""
    scenes = [
        {"type": "hook", "concept": "hook_collision", "badge": "تطوير الذات",
         "title": "لماذا تنسى ما تقرأه؟", "subtitle": "المشكلة في الطريقة",
         "narr": "لماذا تنسى ما تقرأه بعد أيام؟"},
        {"type": "image", "concept": "phone_mockup", "badge": "القصة",
         "title": "افتح هاتفك وابدأ التسجيل", "subtitle": "تطبيق واحد يكفي",
         "narr": "افتح هاتفك وابدأ التسجيل في تطبيق واحد."},
        {"type": "stat", "concept": "counter_flip", "badge": "العادة الأولى",
         "title": "اقرأ عشرة دقائق يومياً", "value": 10, "suffix": "دقيقة",
         "subtitle": "قبل النوم", "narr": "اقرأ عشرة دقائق كل يوم قبل النوم."},
        {"type": "image", "concept": "steps_podium", "badge": "الخطوة 02",
         "title": "اشرح الفكرة بكلماتك", "subtitle": "بأسلوبك الخاص",
         "narr": "اشرح الفكرة بكلماتك الخاصة بعد كل فصل."},
        {"type": "image", "concept": "glass_cards", "badge": "الآلية",
         "title": "التكرار المتباعد يثبّت الذاكرة", "subtitle": "لأن الدماغ يقوّي المسارات",
         "narr": "التكرار المتباعد يثبت الذاكرة في الدماغ."},
        {"type": "image", "concept": "stamp_wrong", "badge": "تحذير",
         "title": "الطريقة الخاطئة", "bad": "القراءة السريعة دون توقف",
         "good": "القراءة المتأنية مع تلخيص", "narr": "القراءة السريعة دون توقف طريقة خاطئة."},
        {"type": "stat", "concept": "progress_ring", "badge": "حقيقة",
         "title": "70% من المعلومات تتبخر", "value": 70, "suffix": "%", "ring_pct": 0.7,
         "subtitle": "دون مراجعة", "narr": "سبعون في المئة من المعلومات تتبخر سريعاً."},
        {"type": "checklist", "concept": "checklist", "badge": "الخطة",
         "title": "ثلاث خطوات للنجاح", "items": ["توقف ولخص", "اشرح الفكرة", "طبّق فكرة"],
         "narr": "توقف ولخص ثم اشرح الفكرة وطبق فكرة."},
        {"type": "compare", "concept": "compare_split", "badge": "الفرق",
         "title": "الفرق بين الطريقتين", "bad_label": "الخطأ الشائع", "good_label": "الطريقة الصحيحة",
         "bad": "القراءة السلبية", "good": "الاسترجاع النشط",
         "narr": "الخطأ القراءة السلبية والصحيح الاسترجاع النشط."},
        {"type": "image", "concept": "icon_glyph", "badge": "تذكّر",
         "title": "العادات الصغيرة تصنع الفرق", "subtitle": "الاستمرارية أهم من الشدة",
         "narr": "العادات الصغيرة تصنع الفرق مع الاستمرار."},
        {"type": "cta", "concept": "cta_follow", "title": "ما آخر كتاب قرأته؟",
         "cta_text": "اكتب في التعليقات", "subtitle": "تابعنا للمزيد",
         "narr": "ما آخر كتاب قرأته اكتب في التعليقات."},
    ]
    return {
        "name": "concept-fixture", "title": "لماذا يجب عليك تقوية ذاكرتك", "topic": "لماذا يجب عليك تقوية ذاكرتك",
        "inferred_goal": "تثقيفي", "template": "pro", "style": "cinematic_dark", "pack": "mind",
        "music": "cinematic", "sfx": "soft", "fps": 30, "crf": 22,
        "voice_tts": {"voice": "ar-SA-HamedNeural", "rate": "+12%"},
        "question": "ما أكثر شيء تنساه عادةً؟", "hashtags": ["#ريدرز_ميكس"],
        "scenes": scenes,
    }


class TestConceptMapping(unittest.TestCase):
    def test_each_concept_has_builder_and_tick_branch(self):
        js = (ROOT / "templates" / "concepts.js").read_text(encoding="utf-8")
        for c in CONCEPTS:
            self.assertIn(f"BUILD.{c} = function", js, f"missing builder for {c}")
            if c == "hook_collision":
                self.assertIn('if (c === "hook_collision")', js)
            else:
                self.assertIn(f'else if (c === "{c}")', js, f"missing tick branch for {c}")
        self.assertIn("CONCEPTS", js)
        self.assertIn("RMConcepts = {", js)
        # Dedicated, synchronized sound design hooks for every concept
        pro = (ROOT / "templates" / "pro.html").read_text(encoding="utf-8")
        for c in CONCEPTS:
            self.assertIn(f'concept === "{c}"', pro, f"missing SFX design for {c}")

    def test_semantic_mapping_of_all_concepts(self):
        self.assertEqual(_pick({"type": "hook", "title": "لماذا تفشل؟"}, category="hook")[0], "hook_collision")
        self.assertEqual(_pick({"type": "cta", "title": "ابدأ الآن"}, category="impact_ending")[0], "cta_follow")
        self.assertEqual(_pick({"type": "image", "title": "x", "cta_text": "تابعنا للمزيد"},
                               category="impact_ending", layout="ending_kinetic_takeaway")[0], "cta_follow")
        self.assertEqual(_pick({"type": "image", "title": "افتح هاتفك وتطبيقاتك"})[0], "phone_mockup")
        self.assertEqual(_pick({"type": "stat", "value": 70, "suffix": "%", "title": "70% من المعلومات"})[0], "progress_ring")
        self.assertEqual(_pick({"type": "stat", "value": 3, "suffix": "×", "title": "3 عادات"})[0], "counter_flip")
        self.assertEqual(_pick({"type": "checklist", "title": "خطة", "items": ["أ", "ب"]})[0], "checklist")
        self.assertEqual(_pick({"type": "image", "title": "x", "items": ["أ", "ب"]})[0], "checklist")
        self.assertEqual(_pick({"type": "compare", "title": "فرق", "bad": "سيء", "good": "جيد"})[0], "compare_split")
        self.assertEqual(_pick({"type": "compare", "bad": "البدء بساعتين ثم التوقف",
                                "good": "البدء بخمس دقائق"},
                               layout="cmp_right_wrong")[0], "stamp_wrong")
        self.assertEqual(_pick({"type": "image", "title": "قبل وبعد", "subtitle": "التحول"},
                               layout="cmp_before_after")[0], "compare_split")
        self.assertEqual(_pick({"type": "quote", "title": "العادات الصغيرة تصنع الفرق"},
                               category="story", layout="story_quote_cinema")[0], "icon_glyph")
        self.assertEqual(_pick({"type": "image", "title": "نص عادي"})[0], "glass_cards")
        self.assertEqual(_pick({"type": "image", "title": "نص عادي"}, prev="glass_cards")[0], "icon_glyph")

    def test_step_series_keeps_podium_and_advances_active_step(self):
        for step, n in ((1, 0), (2, 0), (3, 0)):
            concept, meta = _pick({"type": "image", "badge": f"الخطوة 0{step}", "title": "x"},
                                  prev="steps_podium" if step > 1 else "exp_keyword_spotlight",
                                  idx=step + 1, total=7, step_total=3)
            self.assertEqual(concept, "steps_podium")
            self.assertEqual(meta["step"], step)
        # stand-alone numbered point does not repeat the podium
        concept, _ = _pick({"type": "image", "badge": "الخطوة 02", "title": "x"},
                           prev="steps_podium", step_total=0)
        self.assertNotEqual(concept, "steps_podium")

    def test_hint_validation(self):
        self.assertEqual(_pick({"type": "image", "title": "نص", "concept": "phone_mockup"})[0], "phone_mockup")
        # unknown hint ignored
        self.assertEqual(_pick({"type": "image", "title": "نص", "concept": "not_a_concept"})[0], "glass_cards")
        # hook/cta hints restricted to their categories, no immediate repeat
        self.assertEqual(_pick({"type": "image", "title": "نص", "concept": "hook_collision"})[0], "glass_cards")
        self.assertEqual(_pick({"type": "image", "title": "نص", "concept": "cta_follow"})[0], "glass_cards")
        self.assertNotEqual(_pick({"type": "image", "title": "نص", "concept": "phone_mockup"},
                                  prev="phone_mockup")[0], "phone_mockup")

    def test_plan_scenes_records_concepts_and_avoids_immediate_repeats(self):
        cfg = _concept_fixture_cfg()
        summary = scene_engine.plan_scenes(cfg)
        concepts = [sc["_scene_plan"]["concept"] for sc in cfg["scenes"]]
        expected = CONCEPTS[:9] + ["icon_glyph", "cta_follow"]
        self.assertEqual(concepts, expected)
        self.assertEqual([row["concept"] for row in summary["scenes"]], expected)
        for a, b in zip(concepts, concepts[1:]):
            self.assertNotEqual(a, b, "consecutive scenes must not repeat the same concept")

        # untagged explanation scenes still never repeat back-to-back
        cfg2 = {"title": "اختبار", "scenes": [
            {"type": "image", "title": "نص عادي أول", "narr": "نص عادي أول"},
            {"type": "image", "title": "نص عادي ثاني", "narr": "نص عادي ثاني"},
            {"type": "image", "title": "نص عادي ثالث", "narr": "نص عادي ثالث"},
            {"type": "cta", "title": "تابعنا", "narr": "تابعنا"},
        ]}
        scene_engine.plan_scenes(cfg2)
        cs = [sc["_scene_plan"]["concept"] for sc in cfg2["scenes"]]
        self.assertEqual(cs[0], "hook_collision")
        self.assertEqual(cs[-1], "cta_follow")
        for a, b in zip(cs, cs[1:]):
            self.assertNotEqual(a, b)
        for c in cs:
            self.assertIn(c, scene_engine.CONCEPTS)


class TestIconsAndConceptsAssets(unittest.TestCase):
    def test_icons_are_bundled_lucide_and_cover_all_references(self):
        icons_js = (ROOT / "templates" / "icons.js").read_text(encoding="utf-8")
        concepts_js = (ROOT / "templates" / "concepts.js").read_text(encoding="utf-8")
        self.assertIn("Lucide", icons_js)
        self.assertIn("ISC", icons_js)
        self.assertIn("window.RMIcons", icons_js)
        keys = set(re.findall(r'^\s*"([a-z0-9-]+)"\s*:\s*[\'"]', icons_js, flags=re.M))
        self.assertGreaterEqual(len(keys), 80)
        used = set(re.findall(r'\bicon\(\s*"([a-z0-9-]+)"', concepts_js))
        used |= set(re.findall(r'\bicon\(\s*[a-zA-Z_]+\s*\|\|\s*"([a-z0-9-]+)"', concepts_js))
        core = {"circle-x", "circle-check", "sparkles", "zap", "star", "book-open", "bell", "play",
                "trending-up", "list-ordered", "x", "check", "heart", "bookmark", "message-circle",
                "badge-check"}
        missing = (used | core) - keys
        self.assertEqual(missing, set(), f"concepts reference icons missing from icons.js: {missing}")
        data_part = icons_js.split("window.RMIcons", 1)[1]
        self.assertNotIn("http://", data_part.replace("http://www.w3.org", ""))
        self.assertNotIn("https://", data_part)
        self.assertNotIn("<script", data_part)

    def test_concept_css_uses_only_brand_hex_and_rtl_safe_rules(self):
        pro = (ROOT / "templates" / "pro.html").read_text(encoding="utf-8")
        marker = pro.index("PRO MOTION LANGUAGE v2")
        end = pro.index("</style>", marker)
        block = pro[marker:end]
        allowed = {"#7FE35A", "#5EC93B", "#4BB42A", "#050805", "#0B1A0E", "#15311B", "#EAF3E6", "#AEB9AE"}
        found = {h.upper() for h in re.findall(r"#[0-9a-fA-F]{6}\b", block)}
        self.assertTrue(found.issubset(allowed), f"non-brand colors in concept CSS: {found - allowed}")
        self.assertIn("#caption-zone", block)
        self.assertIn(".cap-corner", block)


class TestConceptSfx(unittest.TestCase):
    def test_new_sfx_kinds_produce_clean_audio(self):
        kinds = ["click", "check", "stamp", "ding", "sweep"]
        m = audio.Mixer("mind", 1.6)
        events = [{"k": k, "t": 0.05 + i * 0.18, "pan": (-0.2 if i % 2 else 0.2)} for i, k in enumerate(kinds)]
        # repeated hits with big flag for stamp/impact must stay clean too
        events += [{"k": "stamp", "t": 1.1, "big": 1}, {"k": "impact", "t": 1.1, "big": 1}]
        m.pro(events, 1.5)
        m.finish(False, None, "soft", None)
        self.assertTrue(np.isfinite(m.out).all())
        peak = float(np.abs(m.out).max())
        self.assertGreater(peak, 0.05)
        self.assertLess(peak, 1.0)

        for k in kinds:
            mi = audio.Mixer("mind", 0.9)
            mi.pro([{"k": k, "t": 0.05}], 0.8)
            mi.finish(False, None, "soft", None)
            rms = float(np.sqrt((mi.out ** 2).mean()))
            self.assertGreater(rms, 1e-4, f"silent {k} synth")
            self.assertLess(float(np.abs(mi.out).max()), 0.8, f"hot {k} synth")


class TestConceptPlaywright(unittest.TestCase):
    def _browser_unavailable(self, reason):
        if os_environ_ci():
            self.fail(f"Playwright Chromium unavailable in CI: {reason}")
        self.skipTest(reason)

    def test_all_concepts_render_rtl_safe_and_animate(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self._browser_unavailable("playwright not installed")

        cfg = _concept_fixture_cfg()
        styles.resolve_style_runtime(cfg, cache_root=ROOT / ".cache", root_dir=ROOT, download_fonts=False)
        scene_engine.plan_scenes(cfg)
        cfg["_tts"] = tts._offline_fallback(cfg["scenes"])
        cfg["captions"] = cfg["_tts"]["captions"]
        cfg["dur"] = cfg["_tts"]["total_dur"]
        cfg["endT"] = cfg["dur"]
        scene_engine.sync_scene_timings(cfg)

        starts, durs = [], []
        cur = 0.0
        for td in cfg["_tts"]["scenes"]:
            starts.append(cur)
            durs.append(float(td["dur"]))
            cur += float(td["dur"])

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(args=["--allow-file-access-from-files", "--disable-dev-shm-usage", "--disable-gpu"])
                pg = browser.new_page(viewport={"width": 1080, "height": 1920})
                errs = []
                pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.add_init_script("window.CFG=" + json.dumps(cfg, ensure_ascii=False))
                pg.goto((ROOT / "templates" / "pro.html").as_uri())
                pg.wait_for_function("window.READY===true", timeout=15000)

                env = pg.evaluate("""() => ({
                    concepts: window.RMConcepts ? window.RMConcepts.CONCEPTS.slice() : [],
                    icons: window.RMIcons ? Object.keys(window.RMIcons).length : 0,
                    events: (window.EVENTS || []).length,
                    eventKinds: [...new Set((window.EVENTS || []).map(e => e.k))],
                })""")
                self.assertEqual(env["concepts"], CONCEPTS)
                self.assertGreaterEqual(env["icons"], 80)
                for k in ("click", "check", "stamp", "ding", "sweep"):
                    self.assertIn(k, env["eventKinds"], f"missing SFX event kind {k}")
                self.assertGreater(env["events"], 60)

                def sample_t(i):
                    # land in the middle of a spoken word so karaoke highlight is deterministic
                    target = starts[i] + min(durs[i] - 0.25, max(1.2, durs[i] * 0.78))
                    words = [w for cap in cfg["captions"] for w in cap["words"]
                             if starts[i] - 0.05 <= w["start"] < starts[i] + durs[i]]
                    pick = None
                    for w in words:
                        if w["start"] <= target <= w["end"]:
                            pick = w
                            break
                    if pick is None and words:
                        pick = min(words, key=lambda x: abs((x["start"] + x["end"]) * 0.5 - target))
                    if pick is not None:
                        return (pick["start"] + pick["end"]) * 0.5
                    return target

                for idx, concept in enumerate(CONCEPTS[:9] + ["icon_glyph", "cta_follow"]):
                    mid = sample_t(idx)
                    pg.evaluate(f"setT({mid:.3f})")
                    info = pg.evaluate("""() => {
                        const wrap = document.querySelector('#hero .cx-wrap');
                        const boxes = window.getLayoutBoxes();
                        const arab = [...document.querySelectorAll('#hero [data-qc], #caption-pill [data-qc]')];
                        const rtlIssues = [];
                        for (const el of arab) {
                            const txt = (el.innerText || '').trim();
                            if (!/[\u0600-\u06FF]/.test(txt)) continue;
                            const cs = getComputedStyle(el);
                            if (cs.direction !== 'rtl' && !el.closest('.cx-stage')) rtlIssues.push('dir:' + cs.direction + ':' + txt.slice(0, 18));
                            if (cs.letterSpacing !== 'normal' && cs.letterSpacing !== '0px') rtlIssues.push('ls:' + cs.letterSpacing + ':' + txt.slice(0, 18));
                        }
                        const qc = [...document.querySelectorAll('#hero [data-qc]')].map(e => e.getAttribute('data-qc'));
                        const dups = qc.filter((v, i) => qc.indexOf(v) !== i);
                        const cap = document.getElementById('caption-pill');
                        const cz = document.getElementById('caption-zone');
                        const cr = cap ? cap.getBoundingClientRect() : null;
                        const zr = cz ? cz.getBoundingClientRect() : null;
                        const img = wrap ? wrap.querySelector('.cx-avatar img') : null;
                        return {
                            concept: wrap ? wrap.getAttribute('data-concept') : null,
                            title: wrap ? (wrap.querySelector('.cx-title') || {}).innerText || '' : '',
                            boxes, rtlIssues, dups,
                            capActive: document.querySelectorAll('#caption-pill .cap-word.active').length,
                            capCorners: document.querySelectorAll('#caption-pill .cap-corner').length,
                            capTop: zr ? zr.top : -1,
                            capH: cr ? cr.height : 0,
                            avatarLoaded: img ? (img.complete && img.naturalWidth > 0) : null,
                            titleLetterSpacing: wrap && wrap.querySelector('.cx-title') ? getComputedStyle(wrap.querySelector('.cx-title')).letterSpacing : '',
                        };
                    }""")
                    self.assertEqual(info["concept"], concept, f"scene {idx} expected {concept}: {info}")
                    self.assertTrue(info["title"].strip(), f"missing headline on {concept}")
                    self.assertEqual(info["rtlIssues"], [], f"RTL issues on {concept}: {info['rtlIssues']}")
                    self.assertEqual(info["dups"], [], f"duplicate data-qc on {concept}: {info['dups']}")
                    self.assertEqual(info["capActive"], 1, f"karaoke active word on {concept}")
                    self.assertEqual(info["capCorners"], 4, "caption tracking box corner anchors")
                    self.assertGreaterEqual(info["capTop"], 225, f"caption band too high on {concept}: {info['capTop']}")
                    self.assertLessEqual(info["capTop"] + info["capH"], 380, f"caption band too tall on {concept}")
                    self.assertIn(info["titleLetterSpacing"], ("normal", "0px"), f"letter-spacing on Arabic title ({concept})")
                    self.assertGreater(len(info["boxes"]), 0, f"no layout boxes on {concept}")
                    for b in info["boxes"]:
                        self.assertGreaterEqual(b["x"], 0, f"left overflow on {concept}: {b}")
                        self.assertLessEqual(b["x"] + b["w"], 1080, f"right overflow on {concept}: {b}")
                        self.assertGreaterEqual(b["y"], 140, f"top safe-zone violation on {concept}: {b}")
                        self.assertLessEqual(b["y"] + b["h"], 1620, f"bottom safe-zone violation on {concept}: {b}")

                def at(idx, t):
                    pg.evaluate(f"setT({t:.3f})")
                    return pg

                # hook_collision: two clashing tiles + VS present and visible
                pg.evaluate(f"setT({starts[0] + 1.0:.3f})")
                hook = pg.evaluate("""() => ({
                    tiles: document.querySelectorAll('.cx-clash-tile').length,
                    vs: parseFloat(getComputedStyle(document.querySelector('.cx-vs')).opacity),
                    claim: parseFloat(getComputedStyle(document.querySelector('.cx-claim')).opacity),
                })""")
                self.assertEqual(hook["tiles"], 2)
                self.assertGreater(hook["vs"], 0.5)
                self.assertGreater(hook["claim"], 0.8)

                # counter_flip: number rolls toward the target value
                pg.evaluate(f"setT({starts[2] + 0.35:.3f})")
                c_early = pg.evaluate("Number(document.querySelector('[data-cx=num]').textContent)")
                pg.evaluate(f"setT({starts[2] + durs[2] * 0.8:.3f})")
                c_late = pg.evaluate("Number(document.querySelector('[data-cx=num]').textContent)")
                self.assertLess(c_early, 10)
                self.assertEqual(c_late, 10)

                # steps_podium: active pod matches the step badge in the scene
                pg.evaluate(f"setT({starts[3] + 1.0:.3f})")
                active_pod = pg.evaluate("(document.querySelector('.cx-pod.active') || {}).getAttribute ? document.querySelector('.cx-pod.active').getAttribute('data-pod') : null")
                self.assertEqual(active_pod, "2")

                # glass_cards: cards stagger in (all visible by late scene) and connector lines draw
                pg.evaluate(f"setT({starts[4] + 0.08:.3f})")
                g_early = pg.evaluate("[...document.querySelectorAll('.cx-gcard')].map(e => parseFloat(getComputedStyle(e).opacity))")
                pg.evaluate(f"setT({starts[4] + durs[4] * 0.75:.3f})")
                g_late = pg.evaluate("[...document.querySelectorAll('.cx-gcard')].map(e => parseFloat(getComputedStyle(e).opacity))")
                self.assertEqual(len(g_late), 3)
                self.assertLess(min(g_early), 0.2)
                self.assertEqual(min(g_late), 1)
                self.assertGreater(pg.evaluate("parseFloat(getComputedStyle(document.querySelector('[data-gline]')).opacity)"), 0.6)

                # stamp_wrong: the X stamp lands after the paper and the fix pill follows
                pg.evaluate(f"setT({starts[5] + 0.2:.3f})")
                s_early = pg.evaluate("parseFloat(getComputedStyle(document.querySelector('[data-cx=stamp]')).opacity)")
                pg.evaluate(f"setT({starts[5] + durs[5] * 0.75:.3f})")
                s_late = pg.evaluate("""() => ({
                    stamp: parseFloat(getComputedStyle(document.querySelector('[data-cx=stamp]')).opacity),
                    fix: parseFloat(getComputedStyle(document.querySelector('[data-cx=fix]')).opacity),
                })""")
                self.assertEqual(s_early, 0)
                self.assertGreater(s_late["stamp"], 0.9)
                self.assertGreater(s_late["fix"], 0.9)

                # progress_ring: arc fills and count reaches the percent value
                pg.evaluate(f"setT({starts[6] + 0.3:.3f})")
                r_early = pg.evaluate("""() => ({
                    n: Number(document.querySelector('[data-cx=rnum]').textContent),
                    off: parseFloat(document.querySelector('[data-cx=arc]').style.strokeDashoffset),
                })""")
                pg.evaluate(f"setT({starts[6] + durs[6] * 0.8:.3f})")
                r_late = pg.evaluate("""() => ({
                    n: Number(document.querySelector('[data-cx=rnum]').textContent),
                    off: parseFloat(document.querySelector('[data-cx=arc]').style.strokeDashoffset),
                })""")
                self.assertLess(r_early["n"], 70)
                self.assertEqual(r_late["n"], 70)
                # 70% ring: offset ends at 30% of the 829px circumference
                self.assertLess(r_late["off"], 300)
                self.assertGreater(r_early["off"], r_late["off"] + 200)

                # checklist: rows tick progressively and the bar fills
                pg.evaluate(f"setT({starts[7] + 0.35:.3f})")
                chk_early = pg.evaluate("document.querySelectorAll('.cx-chk-row.done').length")
                pg.evaluate(f"setT({starts[7] + durs[7] * 0.85:.3f})")
                chk_late = pg.evaluate("""() => ({
                    done: document.querySelectorAll('.cx-chk-row.done').length,
                    prog: parseFloat(document.querySelector('[data-cx=cprog]').style.width),
                    boxBg: getComputedStyle(document.querySelector('.cx-chk-row.done .cx-chk-box')).backgroundColor,
                })""")
                self.assertLess(chk_early, 3)
                self.assertEqual(chk_late["done"], 3)
                self.assertGreater(chk_late["prog"], 95)
                self.assertEqual(chk_late["boxBg"], "rgb(127, 227, 90)")

                # compare_split: good card hidden early, revealed after the spoken pivot
                pg.evaluate(f"setT({starts[8] + 0.30:.3f})")
                cmp_early = pg.evaluate("""() => ({
                    good: parseFloat(getComputedStyle(document.querySelector('[data-anim=cmp_good]')).opacity),
                    bad: parseFloat(getComputedStyle(document.querySelector('[data-anim=cmp_bad]')).opacity),
                })""")
                pg.evaluate(f"setT({starts[8] + durs[8] * 0.82:.3f})")
                cmp_late = pg.evaluate("""() => ({
                    good: parseFloat(getComputedStyle(document.querySelector('[data-anim=cmp_good]')).opacity),
                    vs: parseFloat(getComputedStyle(document.querySelector('[data-anim=cmp_vs]')).opacity),
                    goodStamp: parseFloat(getComputedStyle(document.querySelector('[data-cx=goodstamp]')).opacity),
                })""")
                self.assertLess(cmp_early["good"], 0.2)
                self.assertGreater(cmp_early["bad"], 0.8)
                self.assertGreater(cmp_late["good"], 0.9)
                self.assertGreater(cmp_late["vs"], 0.9)
                self.assertGreater(cmp_late["goodStamp"], 0.9)

                # icon_glyph: glyph tile, orbit ring and satellites render
                pg.evaluate(f"setT({starts[9] + durs[9] * 0.7:.3f})")
                glyph = pg.evaluate("""() => ({
                    sats: document.querySelectorAll('.cx-sat').length,
                    tile: parseFloat(getComputedStyle(document.querySelector('[data-cx=tile]')).opacity),
                    chip: parseFloat(getComputedStyle(document.querySelector('[data-cx=gchip]')).opacity),
                })""")
                self.assertEqual(glyph["sats"], 3)
                self.assertGreater(glyph["tile"], 0.9)
                self.assertGreater(glyph["chip"], 0.9)

                # cta_follow: simulated follow click flips the button to "following"
                pg.evaluate(f"setT({starts[10] + 0.30:.3f})")
                cta_early = pg.evaluate("""() => ({
                    clicked: document.querySelector('[data-cx=btn]').classList.contains('cx-clicked'),
                    flB: parseFloat(getComputedStyle(document.querySelector('[data-cx=flB]')).opacity),
                    brand: (document.querySelector('[data-qc=cta_brand]') || {}).textContent || '',
                })""")
                pg.evaluate(f"setT({starts[10] + min(durs[10] - 0.2, 1.25):.3f})")
                cta_late = pg.evaluate("""() => ({
                    clicked: document.querySelector('[data-cx=btn]').classList.contains('cx-clicked'),
                    flB: parseFloat(getComputedStyle(document.querySelector('[data-cx=flB]')).opacity),
                    flA: parseFloat(getComputedStyle(document.querySelector('[data-cx=flA]')).opacity),
                    heart: parseFloat(getComputedStyle(document.querySelector('[data-cx=heart1]')).opacity),
                })""")
                self.assertFalse(cta_early["clicked"])
                self.assertLess(cta_early["flB"], 0.1)
                self.assertEqual(cta_early["brand"].strip(), "READERS MIX")
                self.assertTrue(cta_late["clicked"])
                self.assertGreater(cta_late["flB"], 0.9)
                self.assertLess(cta_late["flA"], 0.1)
                self.assertGreater(cta_late["heart"], 0.5)

                browser.close()
                self.assertEqual(errs, [], f"Browser console errors: {errs}")
        except Exception as exc:
            if "Executable doesn't exist" in str(exc) or "BrowserType.launch" in str(exc):
                self._browser_unavailable(f"Chromium binary not installed: {exc}")
            raise


def os_environ_ci():
    import os
    return bool(os.environ.get("CI"))


if __name__ == "__main__":
    unittest.main()
