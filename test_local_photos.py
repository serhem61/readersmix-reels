import io
import unittest
from unittest.mock import patch
from PIL import Image
import collage
from test_collage import sample


class LocalPhotos(unittest.TestCase):
    def test_credits_dimensions_and_offline_selection(self):
        entries = collage.catalog()
        with patch("urllib.request.urlopen", side_effect=AssertionError("network")):
            for key, entry in entries.items():
                with Image.open(io.BytesIO(collage.load(key, entry))) as image:
                    self.assertEqual(image.size, (entry["width"], entry["height"]))
                if key.startswith("cutouts/editorial/"):
                    self.assertIn(entry["license"], {"CC0", "Public Domain"})
                    self.assertTrue(entry["creator"] and entry["category"])
                    with self.assertRaises(ValueError):
                        collage.load(key, dict(entry, height=1))
            for text, name in [("تراقب القطة", "chelsea.png"), ("نفحص الشبكية", "retina.jpg"),
                               ("هابل والمجرات", "hubble_deep_field.jpg"), ("داخل الخلية", "cell.png")]:
                cfg = sample(text)
                key = "cutouts/editorial/" + name
                self.assertIn(key, collage.payload(cfg))
                self.assertIn(entries[key]["source"], [a["source_url"] for a in cfg["_attributions"]])

    def test_missing_photo_keeps_icon_fallback(self):
        entries = collage.catalog()
        del entries["cutouts/editorial/chelsea.png"]
        with patch("collage.catalog", return_value=entries):
            self.assertIn("cutouts/cat.png", collage.payload(sample("قط صغير")))
