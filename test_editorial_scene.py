import json
import unittest
from pathlib import Path
import director
from editorial_scene import plan_editorial
from visual_critic import inspect_visual_frames
import numpy as np

def fixture(style="auto"):
    lines=["تعمل ليل نهار، فلماذا لا تنتج؟",
           "الفرق ليس في عدد ساعات العمل بل في مدى تركيزك",
           "20% من أعمالك هي التي تحقق 80% من نتائجك",
           "تشتت طاقتك ثم تعود إلى مهمة واحدة",
           "ركز على الأثر الأكبر لتحقق ما تريد",
           "تابع ريدرز ميكس"]
    return {"template":"pro","style":style,"dur":18,
            "scenes":[{"type":"cta" if i==5 else "image","narr":t,"start":i*3,"end":i*3+3} for i,t in enumerate(lines)],
            "storyboard":[{"scene_index":i,"text_span":t,"metaphor":m} for i,(t,m) in enumerate(zip(lines,["clock_hourglass","scale_balance","trophy","water_ripples","lightbulb","cta_arcs"]))]}

class EditorialSceneTests(unittest.TestCase):
    def test_failure_reproduction_routes_to_structure_not_icons(self):
        cfg=fixture()
        beats=director.plan_storyboard(cfg)["beats"]
        self.assertEqual([b.get("scene_design",{}).get("kind") for b in beats],
                         ["illustrated","contrast","proportions","sequence","illustrated",None])
        self.assertEqual(beats[2]["scene_design"]["values"],[20,80])
        self.assertEqual(beats[0]["scene_design"]["illustration"],"workload_question")
        self.assertEqual(beats[3]["scene_design"]["illustration"],"focus_convergence")
        self.assertEqual(beats[4]["scene_design"]["illustration"],"priority_choice")
        self.assertEqual(beats[0]["teaching_intent"]["renderer"],"editorial")
        self.assertEqual(director.plan_storyboard(fixture("cinematic_dark"))["beats"], beats)

    def test_no_graph_from_ratio_shorthand_or_fabricated_label(self):
        beat={"dur":3,"text_span":"قاعدة 80/20","metaphor":"trophy","scene_design_hint":{"kind":"proportions","phrases":["20% من الوقت","80% من الأرباح"]}}
        self.assertNotEqual(plan_editorial(beat,{},0)["kind"],"proportions")
        beat["text_span"]="لا تعني 20% من الوقت أن 80% من المال مضمونة"
        self.assertNotEqual(plan_editorial(beat,{},0)["kind"],"proportions")

    def test_percentage_labels_preserve_prefix_and_written_numbers(self):
        from editorial_scene import validate_hint
        self.assertIsNone(validate_hint({"kind":[],"phrases":["نص"]}))
        text="تقريبا عشرون بالمئة من أعمالك تحقق ثمانين بالمئة من نتائجك"
        b={"dur":3,"text_span":text,"metaphor":"trophy"}
        plan=plan_editorial(b,{},0)
        self.assertEqual(plan["kind"],"proportions")
        self.assertEqual(plan["values"],[20,80])
        self.assertTrue(plan["phrases"][0].startswith("تقريبا"))
        self.assertEqual(" ".join(plan["phrases"]),text)

    def test_writer_hint_survives_revalidation_and_preserves_literal_mechanism(self):
        raw={"metaphor":"quote_type","scene_design":{"kind":"statement","phrases":["فكرة واضحة"]}}
        validated=director.validate_storyboard_entry(raw)
        self.assertEqual(director.validate_storyboard_entry(validated)["scene_design_hint"],validated["scene_design_hint"])
        self.assertIsNone(plan_editorial({"dur":3,"metaphor":"heart_pulse","text_span":"القلب ينبض"}, {},0))
        text="تبلغ القيمة 3.5 وحدات"
        design=plan_editorial({"dur":3,"metaphor":"quote_type","text_span":text},{},0)
        self.assertEqual(design["phrases"],[text])

    def test_center_icon_repetition_detected_even_when_pixels_differ(self):
        frames=np.random.default_rng(4).integers(0,256,size=(40,100,80),dtype=np.uint8)
        beats=[{"start":i,"end":i+1,"metaphor":m} for i,m in enumerate(("brain","book_open","clock_hourglass","trophy"))]
        self.assertTrue(inspect_visual_frames(frames,beats)["repeated_center_icon"])

    def test_illustrations_require_explicit_relationship(self):
        from editorial_scene import illustration_for
        self.assertIsNone(illustration_for({"kind":"statement"},"تعمل طوال اليوم"))
        self.assertIsNone(illustration_for({"kind":"sequence"},"تشتت الانتباه ثم تزداد المهام"))
        self.assertEqual(illustration_for({"kind":"sequence"},"اقرأ الفكرة ثم اشرحها بكلماتك"),"read_explain")
        self.assertEqual(illustration_for({"kind":"contrast"},"التشفير لا يحذف البيانات بل يجعل قراءتها أصعب"),"encrypted_records")

    def test_short_statement_fills_stage_without_assets_or_duplicate_text(self):
        import engine
        from playwright.sync_api import sync_playwright
        cfg = fixture("animated_characters")
        cfg.pop("storyboard")
        cfg["scenes"][0]["narr"] = "توقف لحظة"
        director.plan_storyboard(cfg)
        with sync_playwright() as pw:
            browser, page, errors = engine._open_page(pw, cfg)
            try:
                for t in (0, 1.5, 2.9, 0):
                    page.evaluate("t => setT(t)", t)
                    self.assertEqual(page.locator("#rm-editorial").inner_text(), "توقف لحظة")
                    self.assertGreaterEqual(page.evaluate("getStageCoverage()"), .35)
                    self.assertFalse(page.evaluate("getTextSafetyBoxes().boxes.some(b => b.clipped)"))
                self.assertFalse(errors)
            finally:
                browser.close()

    def test_browser_structural_layout_safe_and_seekable(self):
        from playwright.sync_api import sync_playwright
        cfg=fixture()
        director.plan_storyboard(cfg)
        with sync_playwright() as p:
            browser=p.chromium.launch(args=["--allow-file-access-from-files","--disable-dev-shm-usage","--disable-gpu"])
            try:
                page=browser.new_page(viewport={"width":1080,"height":1920})
                page.add_init_script("window.CFG="+json.dumps(cfg,ensure_ascii=False))
                page.goto((Path(__file__).resolve().parent/"templates/pro.html").as_uri())
                page.wait_for_function("window.READY===true")
                for i,kind in enumerate(("illustrated","contrast","proportions","sequence","illustrated")):
                    page.evaluate("(t)=>setT(t)",i*3+1.5)
                    self.assertEqual(page.locator("#rm-editorial").get_attribute("data-kind"),kind)
                    self.assertEqual(page.locator("#v4-camera").evaluate("e=>getComputedStyle(e).visibility"),"hidden")
                    for box in page.evaluate("getTextSafetyBoxes().boxes"):
                        self.assertFalse(box["clipped"],box)
                        self.assertLessEqual(box["y"]+box["h"],1565)
                for i,art in ((0,"workload_question"),(3,"focus_convergence"),(4,"priority_choice")):
                    page.evaluate("(t)=>setT(t)",i*3+1.5)
                    self.assertEqual(page.locator("[data-editorial-illustration]").get_attribute("data-editorial-illustration"),art)
                    self.assertGreaterEqual(page.evaluate("getStageCoverage()"),.35)
                    original=page.locator(".rm-illustration").inner_html()
                    page.evaluate("(t)=>setT(t)",i*3+2.1)
                    self.assertNotEqual(original,page.locator(".rm-illustration").inner_html())
                page.evaluate("setT(7.5)")
                before=page.locator("#rm-editorial").inner_html()
                page.evaluate("setT(13)")
                page.evaluate("setT(7.5)")
                self.assertEqual(before,page.locator("#rm-editorial").inner_html())
                page.evaluate("setT(16.5)")
                self.assertTrue(page.locator("#rm-editorial").is_hidden())
            finally:
                browser.close()
