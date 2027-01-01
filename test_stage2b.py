import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import sync_playwright
import engine
import production_model
from test_collage import sample


class DirectionTests(unittest.TestCase):
    def test_export_reflects_final_plan_and_redacts_paths(self):
        cfg = sample()
        cfg.update(name="job", voice="/private/narration.wav", music="/private/bed.mp3")
        with tempfile.TemporaryDirectory() as td, patch.object(engine, "ROOT", Path(td)), \
                patch.dict(os.environ, GITHUB_ACTIONS="true", JOB_ID="qa", REEL_NAME="job"):
            path = engine.export_timeline(cfg, Path(td))
            self.assertEqual(path.read_bytes(), (Path(td)/"dist_out"/path.name).read_bytes())
            self.assertNotIn("/private", path.read_text())
            project = production_model.load_project(path)
            for scene, beat in zip(project.scenes, cfg["_v4_storyboard"]["beats"], strict=True):
                self.assertEqual(scene.narration, beat["text_span"])
                self.assertEqual(scene.art_direction, beat["art_direction"])
                self.assertEqual(scene.tracks[0].clips[0].transition_in, beat["art_direction"]["transition"])
            self.assertEqual(cfg["voice"], "/private/narration.wav")

    def test_rendered_polarities_and_transition_masks(self):
        with sync_playwright() as pw:
            browser, page, errors = engine._open_page(pw, sample())
            try:
                colors, masks = page.evaluate("""() => {
                  const root = document.querySelector(".paper-world");
                  const colors = ["ink","chalk","deep","accent","mid"].map(p => {
                    root.dataset.polarity = p;
                    return getComputedStyle(root, "::before").backgroundColor;
                  });
                  const stage = document.getElementById("v4-stage");
                  const curr = root.parentNode, prev = document.getElementById("v4-slot-prev");
                  prev.style.display = "block";
                  const masks = ["tear","iris","ribbon","stamps","wipe_rtl"].map(transition => {
                    const beat = {art_direction:{transition}};
                    RMCollage.transition(stage,prev,curr,beat,.5);
                    const mask = getComputedStyle(curr).clipPath;
                    RMCollage.transition(stage,prev,curr,beat,1);
                    if (curr.style.clipPath || !stage.querySelector(".paper-transition").hidden)
                      throw Error("transition did not settle");
                    return mask;
                  });
                  return [colors,masks];
                }""")
                self.assertEqual(len(set(colors)), 5)
                self.assertEqual(len(set(masks)), 5)
                self.assertNotIn("none", masks)
                self.assertFalse(errors)
            finally:
                browser.close()
