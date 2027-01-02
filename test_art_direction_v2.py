import unittest

import collage
import director
import production_model
from test_collage import sample


class ArtDirectionTests(unittest.TestCase):
    def test_semantic_selection_and_executable_timeline(self):
        for line, style, mask in [
            ("رحلة في النيل", "archival_collage", "paper"),
            ("كيف تقرأ", "editorial_light", "print"),
            ("صاروخ إلى الفضاء", "clean_explainer", "orbit"),
            ("حقيقة عن الوقت", "bold_poster", "alpha"),
        ]:
            with self.subTest(line=line):
                cfg = sample(line)
                beat = cfg["_v4_storyboard"]["beats"][0]
                ad = beat["art_direction"]
                self.assertEqual(ad["style"], style)
                project = production_model.from_reel_config(cfg)
                self.assertFalse(production_model.validate_project(project))
                scene = project.scenes[0]
                self.assertEqual(scene.camera["keys"], ad["camera_keys"])
                hero = scene.tracks[0].clips[0].layers[1]
                self.assertEqual(hero.mask, mask)
                self.assertEqual([[k.t, k.value] for k in hero.keyframes], ad["layers"][0]["keys"])
                self.assertEqual(project.assets[hero.asset_id]["sha256"], collage.catalog()[hero.asset_id]["sha256"])

    def test_preserves_demonstrations_and_avoids_false_matches(self):
        for line in ("البندول يتأرجح", "رائد في التجارة", "بدون كتب"):
            self.assertFalse(collage.payload(sample(line)))
        cfg = sample("نقرأ الكتاب", "cinematic_dark")
        self.assertIsNone(cfg["_v4_storyboard"]["visual_style"])

    def test_arabic_punctuation_preserves_match_and_spoken_cue(self):
        cfg = sample("هل تتذكر ما تقرأ؟")
        cfg["_tts"]["words"] = [{"text": "تقرأ؟", "start": 1.2, "end": 1.8}]
        director.plan_storyboard(cfg)
        beat = cfg["_v4_storyboard"]["beats"][0]
        self.assertEqual(beat["collage"], [{"id": "photos/bookshelf.png", "at": 1.2}])
        self.assertEqual(beat["text_span"], "هل تتذكر ما تقرأ؟")
        self.assertEqual(beat["visual_style"], "editorial_light")

    def test_continuous_subject_can_cut_without_a_mask(self):
        cfg = dict(template="pro", style="auto", dur=6, scenes=[
            dict(type="image", narr=text, start=i*3, end=(i+1)*3)
            for i, text in enumerate(("صاروخ في السماء", "ينطلق الصاروخ"))])
        director.plan_storyboard(cfg)
        self.assertEqual(cfg["_v4_storyboard"]["beats"][1]["art_direction"]["transition"], "match_cut")
