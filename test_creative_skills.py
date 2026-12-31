import copy
import json
import tempfile
import unittest
from pathlib import Path

import creative_skills as cs
import director


class CreativeSkillsTests(unittest.TestCase):
    def setUp(self):
        self.registry = cs.load_registry()

    def test_all_existing_svg_skills_registered_once(self):
        self.assertEqual({s["entrypoint"] for s in self.registry["skills"]},
                         set(director.METAPHOR_CATALOG))
        self.assertEqual(len(self.registry["skills"]), len(director.METAPHOR_CATALOG))

    def test_search_is_relevant_and_deterministic(self):
        result = cs.search_skills(self.registry, ["learning"])
        self.assertTrue(result)
        self.assertTrue(all("learning" in s["tags"] for s in result))
        self.assertEqual(result, cs.search_skills(self.registry, ["learning"]))

    def test_quantities_and_closing_role_are_guarded(self):
        self.assertIsNone(cs.resolve_svg(self.registry, "stat_callout", role="develop",
                          valid_metaphors=director.VALID_METAPHORS))
        self.assertEqual(cs.resolve_svg(self.registry, "stat_callout", role="develop",
                         valid_metaphors=director.VALID_METAPHORS, has_verified_quantity=True),
                         "svg.stat_callout")
        self.assertIsNone(cs.resolve_svg(self.registry, "cta_arcs", role="hook",
                          valid_metaphors=director.VALID_METAPHORS))
        self.assertEqual(cs.resolve_svg(self.registry, "cta_arcs", role="close",
                         valid_metaphors=director.VALID_METAPHORS), "svg.cta_arcs")

    def test_rejects_unverified_or_networked_ready_skill(self):
        for change in ({"license_status": "unverified"}, {"network": True},
                       {"renderer": "manim"}, {"origin": "external"}):
            bad = copy.deepcopy(self.registry)
            bad["skills"][0].update(change)
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "registry.json"
                path.write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaises(ValueError):
                    cs.load_registry(path)

    def test_duplicate_ids_and_enabled_provider_rejected(self):
        for mutation in ("duplicate", "provider"):
            bad = copy.deepcopy(self.registry)
            if mutation == "duplicate":
                bad["skills"].append(copy.deepcopy(bad["skills"][0]))
            else:
                bad["providers"][0]["state"] = "ready"
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "registry.json"
                path.write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaises(ValueError):
                    cs.load_registry(path)

    def test_untrusted_entrypoint_cannot_resolve(self):
        self.assertIsNone(cs.resolve_svg(self.registry, "arbitrary_script", role="develop",
                          valid_metaphors=director.VALID_METAPHORS))

    def test_storyboard_exposes_skill_metadata_without_changing_contract(self):
        cfg = {"scenes": [{"type": "image", "narr": "العقل والتفكير", "start": 0, "end": 3},
                          {"type": "cta", "narr": "تابعنا", "start": 3, "end": 6}]}
        sb = director.plan_storyboard(cfg)
        for beat in sb["beats"]:
            self.assertEqual(beat["creative_skill_id"], "svg." + beat["metaphor"])
        self.assertEqual(sb["beats"][-1]["creative_skill_id"], "svg.cta_arcs")


if __name__ == "__main__":
    unittest.main()
