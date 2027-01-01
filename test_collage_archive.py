import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import collage
import collage_archive as archive
from test_collage import sample


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for context in (patch.object(archive, "CACHE", self.root),
                        patch.dict(os.environ, RMR_NGA="1"),
                        patch.object(archive, "build_opener")):
            result = context.start()
            self.addCleanup(context.stop)
        self.request = result.return_value.open

    def test_import_then_use_offline_with_attribution(self):
        buf = io.BytesIO()
        archive.Image.new("RGB", (480, 320)).save(buf, format="JPEG")
        jpeg = buf.getvalue()
        self.request.return_value = io.BytesIO(jpeg)
        cfg = sample("جسر قديم")
        piece = cfg["_v4_storyboard"]["beats"][0]["collage"][0]
        key = piece["id"]
        self.assertTrue(key.startswith(archive.PREFIX))
        self.assertEqual(archive.read(key, piece["sha256"]), jpeg)
        self.assertIn(key, collage.payload(cfg))
        self.assertEqual(self.request.call_args.args[0], cfg["_attributions"][0]["source_url"])
        self.assertIn("National Gallery", cfg["_attributions"][0]["creator"])
        with patch.dict(os.environ, RMR_NGA="0"):
            self.assertIn(key, collage.payload(sample("جسر قديم")))
        self.request.assert_called_once()
        next(self.root.glob("*.jpg")).write_bytes(b"bad")
        self.assertNotIn(key, collage.payload(cfg))
        with self.assertRaises(ValueError):
            archive.read("photos/nga/../../anything.jpg", piece["sha256"])

    def test_invalid_or_unavailable_photo_preserves_original_renderer(self):
        self.request.return_value = io.BytesIO(b"not a jpeg")
        self.assertFalse(collage.payload(sample("جسر قديم")))
        self.request.side_effect = TimeoutError()
        self.assertFalse(collage.payload(sample("جسر قديم")))
        self.assertFalse(list(self.root.glob("*.jpg")))

    def test_no_unnecessary_requests(self):
        for text in ("شبكية العين", "صور المجرات", "القطة"):
            self.assertTrue(any(k.startswith("photos/") and k != collage.TEXTURE
                                for k in collage.payload(sample(text))))
        for text in ("بدون جسر", "البندول يتأرجح"):
            self.assertFalse(collage.payload(sample(text)))
        self.request.assert_not_called()

    def test_index_links_are_canonical(self):
        _, topics, entries = archive.index()
        self.assertGreater(len(entries), 5000)
        for uid, (title, artist, kind, tags) in entries.items():
            self.assertTrue(title and artist and tags)
            self.assertIn(uid, topics[tags[0]])
            self.assertIn("https://api.nga.gov/iiif/" + uid + "/", archive.source(uid))
