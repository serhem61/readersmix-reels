import unittest
import numpy as np

from visual_critic import inspect_visual_frames, advisory_checks


class VisualCriticTests(unittest.TestCase):
    def setUp(self):
        self.beats = [{"start":0,"end":2,"metaphor":"brain"},
                      {"start":2,"end":4,"metaphor":"book_open"}]
        self.frames = np.full((21, 480, 270), 12, dtype=np.uint8)

    def test_detects_blank_and_duplicate_distinct_beats(self):
        result = inspect_visual_frames(self.frames,self.beats)
        self.assertEqual(result["low_detail"],[0,1])
        self.assertEqual(result["near_duplicates"],[[0,1]])
        self.assertTrue(all(s=="WARN" for name,s,_ in advisory_checks(result) if name != "repeated hero layout"))

    def test_distinct_detailed_frames_not_flagged(self):
        self.frames[:10,150:330,30:120]=200
        self.frames[10:,150:330,150:240]=200
        result = inspect_visual_frames(self.frames,self.beats)
        self.assertEqual(result["low_detail"],[])
        self.assertEqual(result["near_duplicates"],[])

    def test_same_visual_repeat_and_cta_not_penalized(self):
        self.beats[1]["metaphor"]="brain"
        result = inspect_visual_frames(self.frames,self.beats)
        self.assertEqual(result["near_duplicates"],[])
        self.beats[1]["is_cta"]=True
        self.assertEqual(len(inspect_visual_frames(self.frames,self.beats)["samples"]),1)

    def test_missing_frames_and_bad_timing_are_safe(self):
        self.assertEqual(advisory_checks(inspect_visual_frames([],self.beats)),[])
        self.beats[1]["end"]=float("nan")
        self.assertEqual(len(inspect_visual_frames(self.frames,self.beats)["samples"]),1)

    def test_compact_pixels_preserve_float32_diagnostics(self):
        rng=np.random.default_rng(42)
        frames=rng.integers(0,256,size=(21,480,270),dtype=np.uint8)
        self.assertEqual(inspect_visual_frames(frames,self.beats),
                         inspect_visual_frames(frames.astype(np.float32),self.beats))

    def test_changed_art_same_layout_warns(self):
        self.frames[:10,150:330,30:120] = 200
        self.frames[10:,150:330,30:120] = 100
        result = inspect_visual_frames(self.frames,self.beats)
        self.assertEqual(result["near_duplicates"], [])
        self.assertEqual(result["repeated_layouts"], [[0,1]])

    def test_changed_placement_not_repeated(self):
        self.frames[:10,150:330,30:120] = 200
        self.frames[10:,150:330,150:240] = 200
        self.assertEqual(inspect_visual_frames(self.frames,self.beats)["repeated_layouts"], [])
