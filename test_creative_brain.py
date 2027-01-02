import json
import math
import unittest
from pathlib import Path

import creative_brain as cb
import creative_skills as cs
import director
import styles


class CreativeBrainTests(unittest.TestCase):
    def test_grounded_local_character_actions(self):
        for text,kind,action in (
            ("القطة تمشي","cat","walk"),("الطائر يطير","bird","fly"),("الطائر يهبط بعد الطيران","bird","land"),
            ("الكلب يركض","dog","run"),("الرجل يجلس","man","sit"),
            ("الهيكل العظمي يمشي","skeleton","walk"),("الشخص يقفز","stickman","jump"),
            ("الروبوت يمشي","robot","walk"),("المرأة تمشي","woman","walk")):
            with self.subTest(text=text):
                a=cb.offline_animation({"type":"image","narr":text})
                self.assertIsNotNone(a)
                self.assertEqual(a["characters"][0]["kind"],kind)
                self.assertEqual(a["actions"][0]["action"],action)
                self.assertEqual(a["bg"],"studio")
        for text in ("القطة لا تمشي","الكلب يطير","الكلب يهبط","الرجل يفكر ثم الطفل يركض","القطة والطائر يطير","القطة","الشخص مثل طائر يطير"):
            self.assertIsNone(cb.offline_animation({"type":"image","narr":text}))

    def test_auto_local_fallback_manual_override_and_timing(self):
        scenes=[{"type":"image","narr":"الطائر يطير","start":0,"end":3},
                {"type":"image","narr":"البندول يتأرجح","start":3,"end":6},
                {"type":"cta","narr":"تابعنا","start":6,"end":9}]
        cfg={"title":"تعليم","template":"pro","style":"auto","scenes":scenes}
        styles.resolve_style_runtime(cfg,download_fonts=False)
        self.assertEqual([s["_use_animation"] for s in scenes],[True,False,False])
        beats=director.plan_storyboard(cfg)["beats"]
        self.assertEqual(beats[0]["teaching_intent"]["renderer"],"canvas")
        self.assertEqual(beats[0]["teaching_intent"]["skills"],["canvas.bird"])
        self.assertEqual(beats[1]["teaching_intent"]["renderer"],"svg_composer")
        self.assertEqual(beats[1]["teaching_intent"]["goal"],"demonstrate")
        for b in beats:
            self.assertEqual(b["teaching_intent"]["start"],b["start"])
            self.assertEqual(b["teaching_intent"]["end"],b["end"])
        cfg["style"]="cinematic_dark"
        styles.resolve_style_runtime(cfg,download_fonts=False)
        self.assertEqual([s["_use_animation"] for s in scenes], [True, False, False])

    def test_bird_flight_landing_and_measured_foreground(self):
        from playwright.sync_api import sync_playwright
        root=Path(__file__).resolve().parent
        scenes=[{"type":"image","narr":t,"start":i*3,"end":i*3+3}
                for i,t in enumerate(("الطائر يطير","الطائر يهبط بعد الطيران"))]
        cfg={"template":"pro","style":"auto","title":"حركة الطيور","dur":6,"scenes":scenes}
        styles.resolve_style_runtime(cfg,download_fonts=False)
        self.assertEqual([s["animation"]["actions"][0]["action"] for s in scenes],["fly","land"])
        director.plan_storyboard(cfg)
        with sync_playwright() as p:
            b=p.chromium.launch(args=["--allow-file-access-from-files","--disable-dev-shm-usage","--disable-gpu"])
            try:
                page=b.new_page(viewport={"width":1080,"height":1920})
                page.add_init_script("window.CFG="+json.dumps(cfg,ensure_ascii=False))
                page.goto((root/"templates"/"pro.html").as_uri())
                page.wait_for_function("window.READY===true")
                for t in (0,1.3,3.2,4.5,5.7):
                    page.evaluate("(t)=>setT(t)",t)
                    self.assertEqual(page.locator("#anim-canvas").evaluate("e=>getComputedStyle(e).display"),"block")
                    self.assertGreater(page.evaluate("window.getStageCoverage()"),.15)
                page.evaluate("setT(4.5)")
                first=page.locator("#anim-canvas").evaluate("e=>e.toDataURL()")
                page.evaluate("setT(1.3)")
                page.evaluate("setT(4.5)")
                self.assertEqual(first,page.locator("#anim-canvas").evaluate("e=>e.toDataURL()"))
            finally:
                b.close()

    def test_actual_scientific_3d_map_and_random_seek(self):
        from playwright.sync_api import sync_playwright
        root=Path(__file__).resolve().parent
        cfg={"template":"pro","dur":9,"resolved_style":"cinematic_dark",
             "scenes":[{"type":"image","narr":t,"start":i*3,"end":i*3+3}
                       for i,t in enumerate(("البندول يتأرجح","المكعب يدور","خريطة العالم"))]}
        director.plan_storyboard(cfg)
        with sync_playwright() as p:
            browser=p.chromium.launch(args=["--allow-file-access-from-files","--disable-dev-shm-usage","--disable-gpu"])
            try:
                page=browser.new_page(viewport={"width":1080,"height":1920})
                page.add_init_script("window.CFG="+json.dumps(cfg,ensure_ascii=False))
                page.goto((root/"templates"/"pro.html").as_uri())
                page.wait_for_function("window.READY===true")
                for i,name in enumerate(("pendulum_motion","cube_rotation","world_geography")):
                    page.evaluate("(t)=>setT(t)",i*3+.6)
                    el=page.locator('#v4-slot-curr [data-composed-scene="'+name+'"]')
                    early=el.inner_html()
                    self.assertNotIn("NaN",early)
                    page.evaluate("(t)=>setT(t)",i*3+2.4)
                    self.assertNotEqual(early,el.inner_html())
                    page.evaluate("(t)=>setT(t)",i*3+.6)
                    self.assertEqual(early,el.inner_html())
                self.assertEqual(page.locator("#v4-slot-curr [data-geo-source] path").count(),127)
                states=page.evaluate("Array.from({length:51},(_,i)=>RMSceneComposer.pendulumState(i/50))")
                energies=[.5*v*v+1-math.cos(a) for a,v in states]
                self.assertLess(max(energies)-min(energies),.001)
            finally:
                browser.close()
