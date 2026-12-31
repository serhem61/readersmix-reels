import tempfile
import unittest
from pathlib import Path

from visual_preflight import accept_fit, geometry_risk, preflight
from creative_experience import record_experience, summarize_experience


class VisualPreflightTests(unittest.TestCase):
    def test_accept_only_measured_improvement_without_regression(self):
        self.assertTrue(accept_fit([.2,.1,.03],[.02,.02,.03]))
        self.assertFalse(accept_fit([.2,.1,0],[.02,.02,.02]))
        self.assertFalse(accept_fit([.2,.1,.03],[.05,.02,.03]))
        self.assertFalse(accept_fit([.2,None,.03],[.02,.02,.03]))
        self.assertFalse(accept_fit([.02],[.01]))

    def test_canvas_candidate_requires_coverage_and_no_overlap(self):
        from visual_preflight import accept_canvas_fit
        def m(c,r=0): return {"coverage":c,"risk":r}
        self.assertTrue(accept_canvas_fit([m(.24),m(.30)],[m(.36),m(.40)]))
        self.assertFalse(accept_canvas_fit([m(.24),m(.30)],[m(.36,.08),m(.40)]))
        self.assertFalse(accept_canvas_fit([m(.24),m(.50)],[m(.36),m(.40)]))
        self.assertFalse(accept_canvas_fit([m(.24)],[m(.34)]))
        self.assertFalse(accept_canvas_fit([None],[m(.40)]))

    def test_geometry_measures_text_overlap_and_rejects_clipped_text(self):
        sample={"x":200,"y":500,"w":500,"h":400,
                "texts":[{"x":300,"y":850,"w":300,"h":100,"clipped":False}]}
        self.assertAlmostEqual(geometry_risk(sample),.5)
        sample["h"]=300
        self.assertEqual(geometry_risk(sample),0)
        sample["texts"][0]["clipped"]=True
        self.assertIsNone(geometry_risk(sample))

    def test_browser_variant_changes_real_geometry_without_changing_text(self):
        import json
        from playwright.sync_api import sync_playwright
        import director
        from visual_preflight import GEOMETRY
        cfg={"template":"pro","dur":3,"resolved_style":"dark_cinematic",
             "scenes":[{"type":"image","narr":"الهاتف يشتت قراءة الكتاب","start":0,"end":3}]}
        director.plan_storyboard(cfg)
        self.assertEqual(cfg["_v4_storyboard"]["beats"][0]["composition_id"],"attention_conflict")
        with sync_playwright() as p:
            browser=p.chromium.launch(args=["--allow-file-access-from-files","--disable-dev-shm-usage","--disable-gpu"])
            try:
                page=browser.new_page(viewport={"width":1080,"height":1920})
                page.add_init_script("window.CFG="+json.dumps(cfg,ensure_ascii=False))
                page.goto((Path(__file__).resolve().parent/"templates"/"pro.html").as_uri())
                page.wait_for_function("window.READY===true")
                page.evaluate("setT(1.5)")
                before=page.evaluate(GEOMETRY)
                page.evaluate("window.CFG._v4_storyboard.beats[0].visual_fit='compact';setT(1.5)")
                after=page.evaluate(GEOMETRY)
                self.assertLess(after["w"],before["w"])
                self.assertEqual(after["texts"],before["texts"])
                self.assertAlmostEqual(after["w"]/before["w"],.86,places=2)
            finally:
                browser.close()

    def test_ledger_deduplicates_and_rejects_untrusted_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"experience.sqlite3"
            report=[{"beat":0,"visual":"attention_conflict","accepted":True},
                    {"beat":1,"visual":"recall_comparison","accepted":False},
                    {"beat":2,"visual":"private text","accepted":True}]
            self.assertEqual(record_experience(path,"job",report),2)
            self.assertEqual(record_experience(path,"job",report),0)
            self.assertEqual(summarize_experience(path),{
                "attention_conflict":{"attempts":1,"accepted":1},
                "recall_comparison":{"attempts":1,"accepted":0}})

    def test_experience_prioritizes_proven_repairs_and_keeps_exploration(self):
        from visual_preflight import prioritize_targets
        targets=[(i,{"metaphor":"memory_decay" if i<7 else "active_recall"}) for i in range(10)]
        ordered=prioritize_targets(targets,{"active_recall":{"attempts":8,"accepted":8},
                                            "memory_decay":{"attempts":8,"accepted":1}})
        self.assertEqual(ordered[0][0],7)
        self.assertEqual(len({i for i,_ in ordered}),10)
        self.assertIn(0,[i for i,_ in ordered[:8]])
        self.assertEqual(prioritize_targets(targets,{"active_recall":{"attempts":1,"accepted":1}}),targets)
