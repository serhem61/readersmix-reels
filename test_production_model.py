"""Unit tests for Phase 1 unified production model, capability registry, and collage audit."""
import json
from pathlib import Path
import tempfile
import unittest

import capabilities_registry as cap_reg
import collage
import production_model as pm


class TestProductionModel(unittest.TestCase):
    def test_from_reel_config_adapts_all_checked_in_configs(self):
        configs = sorted(Path("configs").glob("*.json"))
        self.assertGreater(len(configs), 0)
        for path in configs:
            cfg = json.loads(path.read_text(encoding="utf-8"))
            project = pm.from_reel_config(cfg, project_id=path.stem)
            issues = pm.validate_project(project)
            self.assertEqual(issues, [], f"{path.name} failed validation: {issues}")
            self.assertEqual(project.width, 1080)
            self.assertEqual(project.height, 1920)
            self.assertTrue(project.rtl)

    def test_roundtrip_save_load_and_fingerprint(self):
        cfg = {
            "job_id": "test_01",
            "title": "القوة الجزائرية",
            "topic": "تاريخ الجزائر",
            "fps": 30,
            "dur": 6.0,
            "music": "none",
            "voice": "pro",
            "_v4_storyboard": {
                "beats": [
                    {
                        "start": 0.0,
                        "end": 3.0,
                        "role": "hook",
                        "text": "مئة واثنان وثلاثون سنة",
                        "collage": [{"id": "cutouts/compass.png", "x": 0.5, "y": 0.5, "scale": 1.1}],
                    },
                    {
                        "start": 3.0,
                        "end": 6.0,
                        "role": "develop",
                        "text": "قوة لا تُكسر",
                    },
                ]
            },
        }
        p1 = pm.from_reel_config(cfg)
        self.assertEqual(pm.validate_project(p1), [])
        self.assertFalse(p1.music_enabled)
        with tempfile.TemporaryDirectory() as tmp:
            fp = Path(tmp) / "timeline_v2.json"
            p1.save(fp)
            p2 = pm.load_project(fp)
        self.assertEqual(p1.fingerprint(), p2.fingerprint())
        self.assertEqual(len(p2.scenes), 2)
        self.assertEqual(p2.scenes[0].tracks[0].clips[0].asset_refs, ["cutouts/compass.png"])

    def test_validate_catches_rule_violations(self):
        p = pm.Project(
            language="ar",
            rtl=True,
            scenes=[
                pm.Scene(
                    id="s0",
                    index=0,
                    start=0.0,
                    end=2.0,
                    tracks=[
                        pm.Track(
                            id="t0",
                            type="visual",
                            exclusive=True,
                            clips=[
                                pm.Clip(
                                    id="c0",
                                    start=0.0,
                                    end=1.5,
                                    layers=[pm.Layer(id="l0", kind="text", rtl=False, opacity=1.5, blend_mode="bad")],
                                ),
                                pm.Clip(id="c1", start=1.0, end=2.0),
                            ],
                        )
                    ],
                )
            ],
            audio_tracks=[
                pm.Track(id="voice", type="audio"),
                pm.Track(id="voice", type="audio"),
            ],
        )
        issues = pm.validate_project(p)
        joined = "\n".join(issues)
        self.assertIn("overlapping clips", joined)
        self.assertIn("invalid blend_mode", joined)
        self.assertIn("opacity out of [0,1]", joined)
        self.assertIn("rtl=True", joined)
        self.assertIn("single-voice rule", joined)


class TestCapabilitiesRegistry(unittest.TestCase):
    def test_all_seven_domains_present(self):
        for domain in cap_reg.DOMAINS:
            caps = cap_reg.list_capabilities(domain=domain)
            self.assertGreater(len(caps), 0, f"Domain '{domain}' has no capabilities")

    def test_fallback_resolution_when_asset_missing(self):
        resolved = cap_reg.resolve_with_fallback("data.collage_cutout", asset_available=False)
        self.assertEqual(resolved.id, "fx.editorial_card")
        self.assertFalse(resolved.requires_asset)

    def test_deterministic_selection(self):
        s = cap_reg.select_capabilities("hook", has_collage=True, has_numbers=True)
        self.assertIn("typo.highlight_badge", s)
        self.assertIn("data.collage_cutout", s)
        self.assertIn("data.stat_callout", s)

    def test_export_manifest(self):
        m = cap_reg.export_manifest()
        self.assertEqual(m["count"], len(m["capabilities"]))
        self.assertEqual(len(m["domains"]), 7)


class TestCollageAudit(unittest.TestCase):
    def test_audit_catalog_verifies_checked_in_assets(self):
        report = collage.audit_catalog()
        self.assertGreater(report["verified"], 0)
        self.assertEqual(report["invalid"], [], f"Invalid assets found: {report['invalid']}")
        sample = report["items"][0]
        self.assertGreater(sample["width"], 0)
        self.assertGreater(sample["height"], 0)
        self.assertIn(sample["license"], collage.LICENSES)


if __name__ == "__main__":
    unittest.main()
