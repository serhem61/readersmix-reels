import unittest
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
import qc

class FrameMemoryTests(unittest.TestCase):
    def test_decoded_frame_bytes_are_preserved_without_widening(self):
        pixels=np.arange(6*480*270,dtype=np.int64).astype(np.uint8).reshape(6,480,270)
        with patch.object(qc.subprocess,"run",return_value=SimpleNamespace(stdout=pixels.tobytes())):
            decoded=qc.frames("unused.mp4")
        self.assertEqual(decoded.dtype,np.uint8)
        self.assertEqual(decoded.nbytes,pixels.size)
        np.testing.assert_array_equal(decoded,pixels)

    def test_quality_metrics_match_float_reference_on_extreme_transitions(self):
        fr=np.zeros((10,480,270),np.uint8)
        fr[::2]=255
        fr[:,100:300,30:200]=42
        cfg={"fps":30,"endT":2}
        info={"w":1080,"h":1920,"fps":30,"vcodec":"h264","acodec":"aac","sr":48000,
              "size_mb":1,"pix_fmt":"yuv420p","color_range":"tv","dur":8}
        def run(a):
            with patch.object(qc,"frames",return_value=a),patch.object(qc,"probe",return_value=info),patch.object(qc,"loudness",return_value=(-14,-2)):
                return qc.check("unused.mp4",cfg)[3]
        self.assertEqual(run(fr),run(fr.astype(float)))
        self.assertEqual(run(fr)[6][1],"PASS")
