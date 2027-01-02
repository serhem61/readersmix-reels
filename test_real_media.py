import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from playwright.sync_api import sync_playwright

import director
import engine
import media
import production_model
import qc
import styles
import visual_preflight
import writer


def candidate(i=0):
    return dict(title=f"Coastal fortress {i}", creator="Photographer", license="CC BY 4.0",
                foreign_landing_url=f"https://commons.wikimedia.org/wiki/File:{i}.jpg",
                url=f"https://upload.wikimedia.org/{i}.jpg", width=1500, height=1100)


def plan():
    cfg = dict(template="pro", title="رحلة سياحية", duration="short", dur=15,
               scenes=[dict(type="image", title="قلاع الساحل", narr="هنا تظهر قلاع عريقة على شاطئ البحر",
                            image_query="coastal fortress", start=i*5, end=i*5+5)
                       for i in range(3)], _tts={"words":[dict(text="هنا", start=0, end=.5)]})
    cfg["scenes"][0]["animation"] = {"characters":[dict(kind="man", label="مسافر")]}
    styles.resolve_style_runtime(cfg, download_fonts=False)
    director.plan_storyboard(cfg)
    return cfg


class RealMedia(unittest.TestCase):
    def test_context_and_queries(self):
        raw = dict(title="رحلة الجبال", scenes=[dict(type="hook", title="طبيعة ساحرة",
                   narr="تنتشر أشجار النخيل حول مياه النادي الصافية",
                   image_query="palm oasis", image_query_alt="mountain stream")])
        sc = writer.normalize_config(raw, topic=raw["title"], job_id="demo", voice="pro",
                                     music="none")["scenes"][0]
        self.assertIn("مياه الوادي", sc["narr"])
        self.assertEqual(sc["image_queries"], ["palm oasis","mountain stream"])
        raw["title"] = "السباحة في النادي الرياضي"
        self.assertIn("مياه النادي", writer.review_language(raw)["scenes"][0]["narr"])

    def test_untrusted_and_watermarked(self):
        self.assertIsNotNone(media._photo_credit(candidate()))
        self.assertIsNone(media._photo_credit(dict(candidate(),title="Palm leaves, AI generated")))
        self.assertFalse(media._detail_matches("stone masonry", dict(candidate(),title="Troops behind stone masonry")))
        self.assertTrue(media._detail_matches("stone masonry",dict(candidate(),title="Stone masonry closeup")))
        for override in [dict(license="CC BY-SA 4.0"), dict(license="by-nc"), dict(creator=""),
                         dict(license="CC BY"), dict(url="https://localhost/img.jpg"),
                         dict(title="Coastal Fortress watermarked"), dict(license_url="https://example.org")]:
            self.assertIsNone(media._photo_credit(dict(candidate(), **override)))
        with patch("media.urllib.request.build_opener") as opener:
            buf = io.BytesIO()
            Image.new("RGB", (640,480)).save(buf, "JPEG")
            opener.return_value.open.return_value.__enter__.return_value.read.return_value = buf.getvalue()
            with self.assertRaises(ValueError):
                media._get_photo(candidate()["url"])

    def test_location_needs_subject_and_real_photo(self):
        bridge = dict(candidate(), title="Stone bridge in Provence",
                      license_url="https://creativecommons.org/licenses/by/4.0")
        self.assertIsNotNone(media._photo_credit(bridge))
        self.assertIsNone(media._photo_credit(dict(bridge, title="Pont musée painting")))
        unrelated = dict(candidate(1), title="Caravane près Provence")
        queries = ["Avignon roman bridge", "Provence"]
        choices = media._photo_choices(queries, {"Provence": [unrelated,bridge]}, "Avignon","Provence")
        self.assertEqual([(c["title"], scope) for _,c,scope in choices], [(bridge["title"],"region")])
        # A matching town name alone cannot stand in for a specific subject.
        unrelated = dict(candidate(2), title="Avignon town hall")
        wrong_bridge = dict(candidate(3), title="Bridge in Paris France")
        self.assertEqual(media._photo_choices(queries, {"Provence":[unrelated,wrong_bridge]},
                                              "Avignon", "Provence","France"), [])
        detail = dict(candidate(4),title="Stone arch bridge")
        qs = queries+["stone arch bridge"]
        self.assertEqual(media._photo_choices(qs, {qs[-1]:[detail]}, "Avignon","Provence")[0][2],"detail")
        cfg=plan()
        cfg["place_query"]="Avignon"
        cfg["scenes"][0]["narr"]="جبال شاهقة"
        beat=director.plan_storyboard(cfg)["beats"][0]
        self.assertNotIn("collage",beat)

    def test_verified_location_context(self):
        qs = ["Avignon bridge", "stone arch bridge", "France mountains"]
        foreign = dict(candidate(), title="Stone arch bridge in Minneapolis")
        scenery = dict(candidate(1), title="Mountains of France")
        page = dict(candidate(2), title="File:France-p667.jpg")
        self.assertIsNone(media._photo_credit(page))
        wildlife = dict(candidate(2), title="animals_mammal_001", tags=[{"name":"France rocky mountains"}])
        unrelated = dict(candidate(3), title="Park exhibit", tags=wildlife["tags"])
        choices = media._photo_choices(qs, {qs[1]:[foreign], qs[2]:[scenery,wildlife,unrelated]},
                                        "Avignon", "Provence", "France")
        self.assertEqual([(c["title"], scope) for _,c,scope in choices],
                         [(scenery["title"], "illustration")])
        with patch("media.urllib.request.urlopen") as http, patch("media._search_wikimedia") as commons:
            http.return_value.__enter__.return_value.read.return_value = (
                b'{"query":{"pages":{"1":{"title":"Avignon","extract":"Provence France",'
                b'"coordinates":[{"lat":43.95,"lon":4.81}]}}}}')
            media._nearby_commons("Avignon","Provence","Canada")
            commons.assert_not_called()
            media._nearby_commons("Avignon","Provence","France")
            commons.assert_called_once_with("Avignon", nearby=(43.95,4.81))

    def test_no_character_or_repeated_walls_offline(self):
        cfg = plan()
        self.assertFalse(cfg["scenes"][0]["_use_animation"])
        with tempfile.TemporaryDirectory() as folder, patch("media._photo_search", return_value=[]):
            media.plan_photographs(cfg, Path(folder))
        self.assertLessEqual(sum(b.get("scene_design",{}).get("kind") == "statement"
                                 for b in cfg["_v4_storyboard"]["beats"]),1)
        self.assertFalse(cfg.get("_job_photos"))
        failed = [("frame visually filled","FAIL","23.8%")]
        self.assertTrue(qc.release_blockers(failed, factual=True))
        checks = [("frame visually filled","PASS","50%"), ("distinct geographic photographs","FAIL","1")]
        self.assertEqual(qc.release_blockers(checks, factual=True), ["distinct geographic photographs"])
        self.assertFalse(qc.release_blockers(failed, factual=False))
        results = qc.evaluate_layout_qc({"samples": [{"t":0, "stage_coverage":.35}]})
        coverage = next(check for check in results if check[0]=="frame visually filled")
        self.assertEqual(coverage[1], "PASS")
        self.assertIn("35.0%", coverage[2])
        self.assertTrue(visual_preflight.eligible_canvas(
            dict(_use_animation=True, animation=dict(characters=[dict(kind="man",label="مسافر")]))))

    def test_duplicate_payload_and_reused_source(self):
        cfg = plan()
        copies = [candidate(0), candidate(1), dict(candidate(2), foreign_landing_url=candidate(0)["foreign_landing_url"])]
        image = Image.new("RGB", (1500,1100), "olive")
        with tempfile.TemporaryDirectory() as folder, patch("media._get_photo", return_value=(image,"a"*64)), \
                patch("media._photo_search", return_value=copies):
            media.plan_photographs(cfg, Path(folder))
            beats = cfg["_v4_storyboard"]["beats"]
            self.assertEqual(sum("photo" in beat for beat in beats), 1)
            self.assertFalse(qc.release_blockers(qc.photo_checks(cfg)))
            beats[1]["art_direction"]["shot_assets"] = ["b"*64, "a"*64]
            self.assertIn("photo reuse across scenes", qc.release_blockers(qc.photo_checks(cfg)))

    def test_context_only_after_subject_allocation(self):
        cfg = plan()
        cfg["place_query"] = "Town"
        cfg["scenes"][1]["image_queries"] = ["Town oasis"]
        photos = [dict(candidate(i), title=f"Palm leaves {letter}") for i,letter in enumerate("ABC")]
        def search(q):
            return photos if q == "palm leaves" else []
        def fetch(url):
            return Image.new("RGB",(1200,1024)), hashlib.sha256(url.encode()).hexdigest()
        with tempfile.TemporaryDirectory() as folder, patch("media._get_photo",side_effect=fetch), \
                patch("media._photo_search",side_effect=search), patch("media._search_wikimedia",return_value=[]):
            media.plan_photographs(cfg, Path(folder))
            beats = cfg["_v4_storyboard"]["beats"]
            self.assertEqual(beats[1]["photo"]["credit"]["source_url"],photos[0]["foreign_landing_url"])
            self.assertEqual(len({b["photo"]["id"] for b in beats}),3)
            self.assertTrue(all(b["photo"]["scope"]=="detail" for b in beats))
            self.assertFalse(qc.release_blockers(qc.photo_checks(cfg)))

    def test_queries_follow_spoken_subject(self):
        def query(text):
            return media._scene_queries({"text_span":text}, {"image_queries":["same topic"]},
                                        "Town","Region","Country")[0]
        self.assertIn("oasis", query("واحة النخيل"))
        self.assertIn("mountains", query("بين الجبال"))
        self.assertIn("bridge", query("الجسر الروماني"))

    def test_licensed_images_on_pro_stage(self):
        cfg = plan()
        cfg["_tts"]["words"] = [dict(text=w, start=i*.5, end=(i+1)*.5)
                                 for i,w in enumerate("هنا تظهر قلاع عريقة على شاطئ البحر".split())]
        def fetch(url):
            return Image.new("RGB",(1500,1100),"olive"), hashlib.sha256(url.encode()).hexdigest()
        with tempfile.TemporaryDirectory() as folder, patch("media._get_photo",side_effect=fetch), \
                patch("media._photo_search", return_value=[candidate(i) for i in range(3)]) as search:
            media.plan_photographs(cfg, Path(folder))
            search.assert_called_once_with("coastal fortress")
            self.assertEqual(len(cfg["_job_photos"]),3)
            timeline = production_model.from_reel_config(cfg)
            self.assertEqual(len(timeline.assets), 3)
            import visual_critic
            import numpy as np
            report = visual_critic.inspect_visual_frames(np.zeros((75,100,80), dtype=np.uint8),
                                                         cfg["_v4_storyboard"]["beats"])
            self.assertEqual(report["layout_families"], {"photo":3})
            self.assertNotIn(folder, str(timeline.to_dict()))
            self.assertTrue(all(len(s.art_direction["shot_starts"])==2 for s in timeline.scenes))
            media.write_attribution(cfg["_attributions"], Path(folder)/"credits")
            self.assertEqual((Path(folder)/"credits").read_text().count("Photographer"),3)
            with sync_playwright() as pw:
                b, pg, errors = engine._open_page(pw,cfg)
                try:
                    for t, polarity in [(0,"ink"),(5.5,"chalk"),(10.5,"deep"),(2.8,"ink")]:
                        pg.evaluate("t=>setT(t)",t)
                        self.assertGreaterEqual(pg.evaluate("getStageCoverage()"),.35)
                        self.assertEqual(pg.locator("#v4-stage").get_attribute("data-polarity"),polarity)
                        self.assertEqual(pg.locator("#v4-photo img:visible").count(),1)
                        if t==0:
                            self.assertEqual(pg.locator(".v4-cword.active").text_content(),"هنا")
                    self.assertEqual(pg.locator("#v4-stage").get_attribute("data-detail"),"1")
                    for t, count, spoken in [(1.6,2,"عريقة"), (3.1,2,"البحر"), (.6,3,"تظهر")]:
                        pg.evaluate("t=>setT(t)", t)
                        words = pg.locator(".v4-cword")
                        self.assertEqual(words.count(), count)
                        self.assertEqual(pg.locator(".v4-cword.active").text_content(),spoken)
                        self.assertEqual(words.first.evaluate("e=>getComputedStyle(e).direction"),"rtl")
                        self.assertEqual(pg.locator(".v4-cword.active").evaluate("e=>getComputedStyle(e).color"),"rgb(127, 227, 90)")
                        rects = [w.bounding_box() for w in words.all()]
                        self.assertTrue(all(b["x"]+b["width"] <= a["x"]+.1 for a,b in zip(rects,rects[1:])))
                    self.assertFalse(errors)
                finally:
                    b.close()
