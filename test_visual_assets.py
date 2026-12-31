import unittest
from visual_assets import load_library,find_assets,select_trial_assets,check_glb
import styles

class VisualLibraryTests(unittest.TestCase):
    def test_exact_local_sources_and_binary_validation(self):
        lib=load_library(verify=True)
        self.assertEqual(len(lib["assets"]),3)
        self.assertEqual(len(lib["files"]),18)
        self.assertEqual(len(find_assets("bird","fly",trial=True,library=lib)),1)
        self.assertEqual(find_assets("bird","fly",library=lib),[])
        self.assertEqual(find_assets("documents","sort",trial=True,library=lib),[])
        with self.assertRaises(ValueError):
            check_glb(b"not a GLB")

    def test_selector_is_evidence_bound_and_default_off(self):
        cfg={"template":"pro","title":"الطيور","style":"auto","scenes":[
            {"type":"image","narr":"الطائر يطير","start":0,"end":3},
            {"type":"image","narr":"الطائر يهبط","start":3,"end":6},
            {"type":"image","narr":"القطة تمشي","start":6,"end":9},
            {"type":"cta","narr":"تابعنا","start":9,"end":12}]}
        styles.resolve_style_runtime(cfg,download_fonts=False)
        self.assertEqual(select_trial_assets(cfg),[])
        rows=select_trial_assets(cfg,enabled=True)
        self.assertEqual([r["scene"] for r in rows],[0,1])
        self.assertEqual([r["motion"] for r in rows],["fly","land"])
        self.assertEqual(select_trial_assets(cfg),[])
        self.assertTrue(all("_visual_asset_id" not in s for s in cfg["scenes"]))
