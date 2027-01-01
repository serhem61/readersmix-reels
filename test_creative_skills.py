import copy
import json
import tempfile
import unittest
from pathlib import Path

import creative_skills as cs
import director


class CreativeSkillsTests(unittest.TestCase):
    def setUp(self):
        self.registry = cs.load_registry()

    def test_all_existing_svg_skills_registered_once(self):
        self.assertEqual({s["entrypoint"] for s in self.registry["skills"]},
                         set(director.METAPHOR_CATALOG))
        self.assertEqual(len(self.registry["skills"]), len(director.METAPHOR_CATALOG))

    def test_search_is_relevant_and_deterministic(self):
        result = cs.search_skills(self.registry, ["learning"])
        self.assertTrue(result)
        self.assertTrue(all("learning" in s["tags"] for s in result))
        self.assertEqual(result, cs.search_skills(self.registry, ["learning"]))

    def test_quantities_and_closing_role_are_guarded(self):
        self.assertIsNone(cs.resolve_svg(self.registry, "stat_callout", role="develop",
                          valid_metaphors=director.VALID_METAPHORS))
        self.assertEqual(cs.resolve_svg(self.registry, "stat_callout", role="develop",
                         valid_metaphors=director.VALID_METAPHORS, has_verified_quantity=True),
                         "svg.stat_callout")
        self.assertIsNone(cs.resolve_svg(self.registry, "cta_arcs", role="hook",
                          valid_metaphors=director.VALID_METAPHORS))
        self.assertEqual(cs.resolve_svg(self.registry, "cta_arcs", role="close",
                         valid_metaphors=director.VALID_METAPHORS), "svg.cta_arcs")

    def test_rejects_unverified_or_networked_ready_skill(self):
        for change in ({"license_status": "unverified"}, {"network": True},
                       {"renderer": "manim"}, {"origin": "external"}):
            bad = copy.deepcopy(self.registry)
            bad["skills"][0].update(change)
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "registry.json"
                path.write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaises(ValueError):
                    cs.load_registry(path)

    def test_duplicate_ids_and_enabled_provider_rejected(self):
        for mutation in ("duplicate", "provider"):
            bad = copy.deepcopy(self.registry)
            if mutation == "duplicate":
                bad["skills"].append(copy.deepcopy(bad["skills"][0]))
            else:
                bad["providers"][0]["state"] = "ready"
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "registry.json"
                path.write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaises(ValueError):
                    cs.load_registry(path)

    def test_untrusted_entrypoint_cannot_resolve(self):
        self.assertIsNone(cs.resolve_svg(self.registry, "arbitrary_script", role="develop",
                          valid_metaphors=director.VALID_METAPHORS))

    def test_storyboard_exposes_skill_metadata_without_changing_contract(self):
        cfg = {"scenes": [{"type": "image", "narr": "العقل والتفكير", "start": 0, "end": 3},
                          {"type": "cta", "narr": "تابعنا", "start": 3, "end": 6}]}
        sb = director.plan_storyboard(cfg)
        for beat in sb["beats"]:
            self.assertEqual(beat["creative_skill_id"], "svg." + beat["metaphor"])
        self.assertEqual(sb["beats"][-1]["creative_skill_id"], "svg.cta_arcs")

    def test_composition_selection_requires_explicit_meaning(self):
        self.assertEqual(cs.select_composition("الهاتف يشتت قراءة الكتاب", "develop", 3), "attention_conflict")
        self.assertEqual(cs.select_composition("الاسترجاع النشط بدلا من قراءة الكتاب", "hook", 3), "recall_comparison")
        for text in ("الهاتف", "القراءة", "الهاتف لا يشتت قراءة الكتاب"):
            self.assertIsNone(cs.select_composition(text, "develop", 3))
        self.assertIsNone(cs.select_composition("الهاتف يشتت قراءة الكتاب", "close", 3))

    def test_arabic_variants_and_negative_evidence(self):
        for text, skill in (
            ("يلهيك الموبايل أثناء قراءة الكتاب", "attention_conflict"),
            ("كيف تدخر المال كل شهر", "saving_wallet"),
            ("تشفر ملفات هاتفك", "device_security"),
            ("تسرد الوثائق تاريخ المدينة", "historical_records"),
        ):
            with self.subTest(text=text):
                self.assertEqual(cs.select_composition(text, "develop", 3), skill)
                self.assertIsNone(cs.select_composition("لن " + text, "develop", 3))
                self.assertIsNone(cs.select_composition(text, "develop", 1))

    def test_cue_is_unique_and_local_to_the_current_beat(self):
        words = [{"text": "الهاتف", "start": t, "end": t + .35} for t in (.7, 3.1)]
        cfg = {"scenes": [{"type": "image", "narr": "الهاتف يشتت قراءة الكتاب",
                           "start": 0, "end": 3}], "_tts": {"words": words}}
        beat = director.plan_storyboard(cfg)["beats"][0]
        self.assertAlmostEqual(beat["composition_cue"]["start"], .7)
        words.append({"text": "هاتفك", "start": 2.1, "end": 2.3})
        self.assertNotIn("composition_cue", director.plan_storyboard(cfg)["beats"][0])
        cfg["_tts"] = {}
        self.assertNotIn("composition_cue", director.plan_storyboard(cfg)["beats"][0])

    def test_composer_renders_multiple_real_assets_and_seeks(self):
        from playwright.sync_api import sync_playwright
        root = Path(__file__).resolve().parent
        cfg = {"template":"pro","resolved_style":"cinematic_dark","dur":6,
               "scenes":[{"type":"image","narr":text,"start":3*i,"end":3*(i+1)}
                         for i,text in enumerate(("الهاتف يشتت قراءة الكتاب",
                         "الاسترجاع النشط بدلا من قراءة الكتاب"))]}
        director.plan_storyboard(cfg)
        self.assertEqual([b["composition_id"] for b in cfg["_v4_storyboard"]["beats"]],
                         ["attention_conflict","recall_comparison"])
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--allow-file-access-from-files","--disable-dev-shm-usage","--disable-gpu"])
            try:
                page = browser.new_page(viewport={"width":1080,"height":1920})
                page.add_init_script("window.CFG="+json.dumps(cfg,ensure_ascii=False))
                page.goto((root/"templates"/"pro.html").as_uri())
                page.wait_for_function("window.READY===true")
                for i,kind in enumerate(("attention_conflict","recall_comparison")):
                    el = page.locator('#v4-slot-curr [data-composed-scene="'+kind+'"]')
                    page.evaluate("(t)=>setT(t)",i*3+.6)
                    if kind == "attention_conflict":
                        right = page.locator("#v4-kinetic-text").evaluate("el => el.getBoundingClientRect().right")
                        self.assertLessEqual(right, 980)
                    early = el.inner_html()
                    self.assertGreaterEqual(el.locator("[data-asset]").count(),2)
                    page.evaluate("(t)=>setT(t)",i*3+2.4)
                    self.assertNotEqual(early,el.inner_html())
                    page.evaluate("(t)=>setT(t)",i*3+.6)
                    self.assertEqual(early,el.inner_html())
                # Absolute voice timing must override proportional animation progress.
                render = """t => RMSceneComposer.render('device_security', .9, t,
                                                       {start: 1, end: 1.6})"""
                before = page.evaluate(render, .8)
                self.assertEqual(before, page.evaluate(render, 1))
                self.assertNotEqual(before, page.evaluate(render, 1.3))
                self.assertEqual(before, page.evaluate(render, .8))
                self.assertEqual(page.evaluate("RMTabler.render('bad<script>',0,0,24)"),"")
                self.assertEqual(page.evaluate("RMTabler.render('book',0,0,24,'red')"),"")
            finally:
                browser.close()

    def test_new_compositions_route_conservatively(self):
        cases = (
            ("تشفير بيانات الهاتف","device_security"),
            ("الادخار يعني حفظ جزء من المال","saving_wallet"),
            ("الوثائق توثق تاريخ المجتمع","historical_records"),
        )
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(cs.select_composition(text, "develop", 3), expected)
                self.assertIsNone(cs.select_composition("لا "+text, "develop", 3))
        self.assertIsNone(cs.select_composition("حماية بيانات الحاسوب","develop",3))

    def test_science_and_geography_capabilities_are_registered(self):
        for text, name in (("البندول يتأرجح","pendulum_motion"),("المكعب يدور","cube_rotation"),("خريطة العالم","world_geography")):
            self.assertEqual(cs.select_composition(text,"develop",3),name)
            self.assertEqual(cs.resolve_capability(self.registry,"svg_composer",name,"develop"),"composition."+name)
            self.assertIsNone(cs.resolve_capability(self.registry,"svg_composer",name,"close"))
        self.assertIsNone(cs.resolve_capability(self.registry,"svg_composer","arbitrary","develop"))

    def test_expanded_assets_match_original_pinned_paths(self):
        import hashlib
        import re
        root=Path(__file__).resolve().parent
        pack=json.loads((root/"assets/tabler/pack.json").read_text())
        self.assertEqual(pack["commit"],"e8fcec66034d15fa893d4d3c740e584f8518ed44")
        source=(root/"templates/tabler_assets.js").read_text()
        start=source.index("const paths = ")+len("const paths = ")
        actual,_=json.JSONDecoder().raw_decode(source[start:])
        self.assertEqual(set(actual),set(pack["assets"]))
        for name,item in pack["assets"].items():
            raw=item["svg"].encode("utf-8")
            self.assertEqual(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest(),item["blob"])
            self.assertEqual(actual[name],re.findall(r'<path d="([^"]+)" />',item["svg"]))


if __name__ == "__main__":
    unittest.main()
