import unittest
import numpy as np
import audio


class TestDucking(unittest.TestCase):
    def test_exact_depth_and_release(self):
        sr = 8000
        voice = np.zeros((sr*3, 2))
        voice[sr:sr*2] = .15
        bed = np.full_like(voice, .1)
        out, stats = audio._sidechain_duck_music(bed, voice, sr)
        self.assertAlmostEqual(20*np.log10(out[sr,0]/out[0,0]), -18)
        self.assertAlmostEqual(out[-1,0], out[0,0])
        self.assertAlmostEqual(stats["duck_db"], -18)
        self.assertTrue(np.allclose(out[:,0], out[:,1]))
        self.assertIsNone(audio.Mixer("mind", 1).build_music(False, 80))
        self.assertIsNone(audio.Mixer("mind", 1).build_music("none", 80))
