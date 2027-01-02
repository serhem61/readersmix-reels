"""Production storyboard and frame seeks only. No media generation or network."""
import unittest

from playwright.sync_api import sync_playwright

import creative_brain
import director
import engine
import production_model
import styles
from test_collage import sample


def planned(line, animation=None):
    cfg = sample(line, "cinematic_dark")
    if animation:
        cfg["scenes"][0]["animation"] = animation
    cfg["_tts"]["words"] = [
        dict(text=word, start=i*.5, end=i*.5+.4) for i, word in enumerate(line.split())
    ]
    styles.resolve_style_runtime(cfg, download_fonts=False)
    director.plan_storyboard(cfg)
    return cfg


class SpokenToolsTests(unittest.TestCase):
    def test_only_matching_capabilities_reach_timeline(self):
        for cfg, tool in [
            (sample(), "cam.detail_focus"),
            (planned("خريطة أفريقيا ثم آسيا"), "data.map_focus"),
            (planned("المكعب له رؤوس، وحواف وأوجه"), "data.geometry_build"),
            (planned("الطائر يطير"), "anim.verb_cue"),
        ]:
            with self.subTest(tool=tool):
                project = production_model.from_reel_config(cfg)
                self.assertFalse(production_model.validate_project(project))
                self.assertEqual(project.scenes[0].capabilities.count(tool), 1)
                clip = project.scenes[0].tracks[0].clips[0]
                self.assertEqual(clip.capability_id,
                                 "data.collage_cutout" if tool == "cam.detail_focus" else tool)
                self.assertEqual(project.scenes[0].art_direction[tool],
                                 cfg["_v4_storyboard"]["beats"][0]["art_direction"][tool])
                self.assertNotIn(tool, project.scenes[-1].capabilities)

    def test_motion_on_verb_preserves_authored_actions(self):
        line = "الطائر يطير"
        cfg = planned(line)
        anim = cfg["scenes"][0]["animation"]
        self.assertAlmostEqual(anim["actions"][0]["start"], .5/3)
        self.assertEqual(anim["characters"][0]["x"], anim["actions"][0]["from_x"])
        authored = creative_brain.offline_animation({"narr": line})
        authored["actions"][0]["start"] = .37
        manual = planned(line, authored)["scenes"][0]["animation"]
        self.assertEqual(manual["actions"][0]["start"], .37)
        cfg["_tts"]["words"] = []
        director.plan_storyboard(cfg)
        self.assertEqual(anim["actions"][0]["start"], 0)

    def test_no_invented_targets_or_ambiguous_cues(self):
        for line, tool in [("خريطة أفريقيا ثم أفريقيا", "data.map_focus"),
                           ("خريطة العالم", "data.map_focus"),
                           ("المكعب يدور", "data.geometry_build"),
                           ("لا، تظهر أوجه المكعب", "data.geometry_build"),
                           ("الطائر يطير ثم يطير", "anim.verb_cue")]:
            ad = planned(line)["_v4_storyboard"]["beats"][0]["art_direction"]
            self.assertNotIn(tool, ad)

    def test_production_dom_seeks(self):
        with sync_playwright() as pw:
            cfg = planned("خريطة أفريقيا ثم آسيا")
            cfg["_v4_storyboard"]["beats"][0]["headline"] = "أفريقيا آسيا"
            browser, pg, errors = engine._open_page(pw, cfg)
            try:
                def frame(t):
                    pg.evaluate("t=>setT(t)", t)
                    return pg.locator("[data-map-window]").evaluate(
                        "el=>[el.getAttribute('viewBox'),getComputedStyle(el).overflow]")
                initial = frame(.1)
                self.assertEqual(initial, ["38.000 170.000 564.000 300.000", "hidden"])
                land = pg.locator("[data-geo-source]").element_handle()
                africa = frame(1.1)
                self.assertNotEqual(initial, africa)
                tracked = pg.locator(".v4-kword.tracked")
                self.assertEqual(tracked.all_text_contents(), [])
                self.assertNotEqual(frame(1.85), africa)
                self.assertEqual(tracked.all_text_contents(), ["آسيا"])
                frame(.7)
                self.assertEqual(tracked.all_text_contents(), ["أفريقيا"])
                self.assertTrue(land.evaluate("el=>el.isConnected"))
                frame(3.1)
                self.assertEqual(frame(1.1), africa)
                self.assertFalse(errors)
            finally:
                browser.close()

            cfg = planned("المكعب له رؤوس، وحواف وأوجه")
            browser, pg, errors = engine._open_page(pw, cfg)
            try:
                def build(t):
                    pg.evaluate("t=>setT(t)", t)
                    return pg.evaluate("""() => Object.fromEntries(
                        [...document.querySelectorAll('[data-build]')].map(el =>
                        [el.dataset.build, Number(el.getAttribute('opacity') ??
                        el.getAttribute('stroke-dashoffset'))]))""")
                self.assertEqual(build(.8), dict(vertices=0, edges=1, faces=.22))
                self.assertEqual(pg.locator('[data-build=edges] line').count(), 12)
                self.assertEqual(pg.locator('[data-build=vertices] circle').count(), 8)
                self.assertEqual(build(1.45)["vertices"], 1)
                middle = build(1.7)
                self.assertAlmostEqual(middle["edges"], .5)
                self.assertEqual(build(2.5), dict(vertices=1, edges=0, faces=1))
                self.assertEqual(build(1.7), middle)
                self.assertFalse(errors)
            finally:
                browser.close()

            cfg = sample()
            browser, pg, errors = engine._open_page(pw, cfg)
            try:
                keys = cfg["_v4_storyboard"]["beats"][0]["art_direction"]["camera_keys"]
                self.assertEqual(len(keys), 4)
                for t, x, zoom in keys[:-1]:
                    pg.evaluate("t=>setT(t)", t)
                    pose = pg.evaluate("""() => { const m = new DOMMatrix(getComputedStyle(
                        document.querySelector('#v4-camera')).transform); return [m.e,m.a] }""")
                    self.assertAlmostEqual(pose[0], x, delta=.06)
                    self.assertAlmostEqual(pose[1], zoom, delta=.0001)
                self.assertFalse(errors)
            finally:
                browser.close()
