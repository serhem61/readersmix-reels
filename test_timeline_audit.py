import unittest
from timeline_audit import timeline_words, check_timeline
import director


class TimelineAuditTests(unittest.TestCase):
    def test_nested_provider_words_are_absolute_and_validated(self):
        tts={"scenes":[{"words":[{"text":"أولا","start":.1,"end":.8},
                                  {"text":"bad","start":float("nan"),"end":3}]},
                       {"words":[{"text":"ثانيا","start":4.1,"end":5}]}]}
        words=timeline_words(tts)
        self.assertEqual([w["start"] for w in words],[.1,4.1])
        self.assertEqual(timeline_words({"words":words,"scenes":tts["scenes"]}),words)

    def test_storyboard_uses_nested_provider_boundaries(self):
        cfg={"scenes":[{"type":"image","narr":"العقل يتعلم الكتاب مفيد","start":0,"end":6}],
             "storyboard":[{"scene_index":0,"text_span":"العقل يتعلم","metaphor":"brain"},
                           {"scene_index":0,"text_span":"الكتاب مفيد","metaphor":"book_open"}],
             "_tts":{"scenes":[{"words":[{"text":"العقل","start":.1,"end":.4},{"text":"يتعلم","start":.5,"end":.9},
                                       {"text":"الكتاب","start":1.7,"end":2.5},{"text":"مفيد","start":3,"end":4}]}]}}
        beats=director.plan_storyboard(cfg)["beats"]
        self.assertEqual(len(beats),2)
        self.assertAlmostEqual(beats[1]["start"],1.7)

    def test_audit_detects_missing_caption_or_truncated_video(self):
        cfg={"fps":30,"_tts":{"scenes":[{"timing_source":"audio_estimated","words":[{"text":"نص","start":2,"end":3}]}]},
             "_v4_storyboard":{"beats":[{"start":0,"end":4}]},
             "captions":[{"start":0,"end":1}]}
        r={name:status for name,status,_ in check_timeline(cfg,2.8)}
        self.assertEqual(r["spoken timing covered by storyboard"],"PASS")
        self.assertEqual(r["spoken timing covered by captions"],"WARN")
        self.assertEqual(r["last word within encoded video"],"WARN")
