"""Offline test: no network, no real voice. Uses a synthetic tone as the 'reference'
and a fake generator, to check clone_tts returns the same shape as tts.synthesize_scenes."""
import base64
import os
import shutil
import subprocess
import tempfile
import unittest

import numpy as np
import clone_tts


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is required to build the clone reference tone")
class TestCloneTtsOffline(unittest.TestCase):
    def test_clone_tts_offline_shape(self):
        tmp = tempfile.mkdtemp()
        tone = os.path.join(tmp, "tone.opus")
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=d=6", "-c:a", "libopus", tone],
            check=True,
        )
        os.environ["VOICE_REF_B64"] = base64.b64encode(open(tone, "rb").read()).decode()
        os.environ["VOICE_REF_TEXT"] = "نص تجريبي"
        cfg = {"voice_tts": "clone", "scenes": [
            {"type": "hook", "narr": "هل تعرف لماذا تفشل عاداتك؟"},
            {"narr": "السبب بسيط؛ أنت تبدأ بخطوات كبيرة جدًا، والحل أن تبدأ صغيرًا."},
            {"type": "cta", "narr": "تابع ريدرز ميكس للمزيد."}]}
        self.assertTrue(clone_tts.is_clone_cfg(cfg))
        fake = lambda narr: (0.2 * np.sin(np.arange(int(44100 * len(narr) * 0.06)) / 20)).astype(np.float32)
        d = clone_tts.synthesize_scenes_clone(cfg, tmp, generate_fn=fake)
        self.assertEqual(d["mode"], "voxcpm_clone")
        self.assertTrue(os.path.exists(d["voice_path"]))
        self.assertEqual(len(d["scenes"]), 3)
        self.assertTrue(d["captions"])
        self.assertGreater(d["total_dur"], 3)
        self.assertTrue(all(s["words"] for s in d["scenes"]))
        self.assertFalse(any(f.endswith("ref.wav") for _, _, fs in os.walk(tmp) for f in fs))
        print("OK", d["total_dur"], "s,", len(d["captions"]), "caption phrases")


if __name__ == "__main__":
    unittest.main()
