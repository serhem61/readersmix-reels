# CODEX_HANDOFF — Readers Mix Autonomous Video Production Engine

> **Purpose:** Complete, actionable handoff for Codex (connected to GitHub `serhem61/readersmix-reels`). Everything below honors all hard rules in `AGENTS.md` (official logo, exact brand palette, zero invented numbers, single voice per video, Arabic RTL correctness, Android release contract, free tier only, zero secrets/audio in repo).

---

## 1. What Is Already Implemented & Verified in This Package

| File | Role | Status |
|---|---|---|
| `production_model.py` | Unified deterministic `Project -> Scene -> Track -> Clip -> Layer` timeline IR (`schema_version = "2.0"`), validation invariants, SHA-256 `fingerprint()`, and non-destructive `from_reel_config(cfg)` adapter preserving `art_direction`. | **Done & tested** |
| `capabilities_registry.py` | Structured registry across all 7 domains (`timeline`, `animation`, `compositing`, `camera`, `visual_fx`, `typography`, `data_explainers`) with 19 reusable capabilities, rules, renderer bindings, and `resolve_with_fallback()`. | **Done & tested** |
| `smart_director.py` | Autonomous art-direction & anti-repetition engine: assigns non-repeating `polarity` (brand tokens only), `layout` (5 archetypes), `transition` (5 types), and `camera_move` (5 moves), plus bounded auto-repair and `audit_storyboard()` QA scoring. | **Done & tested** |
| `director.py` | Wired `smart_director.direct_beats(beats)` right after `plan_collage(cfg, beats)`. Emits `beat["art_direction"]` and `sb["art_direction_audit"]` (additive only — zero breaking change). | **Done & tested** |
| `templates/collage.js` | Upgraded from 1 hardcoded layout to **5 distinct spatial layouts** (`hero_center`, `split_diagonal`, `depth_orbit`, `corner_anchor`, `editorial_stack`), dynamic `data-polarity` / `data-layout` / `data-camera` attributes, per-camera motion (`push_in`, `pull_out`, `pan_rtl`, `pan_ltr`, `parallax_drift`), and layered parallax depth. Fully backward-compatible when `art_direction` is absent. | **Done (`node --check` OK) — verify visually in Playwright CI** |
| `collage.py` | Added zero-network `audit_catalog()` verifying license, SHA-256, file presence, and real pixel dimensions (`43/43 verified, 0 missing, 0 invalid`). | **Done & tested** |
| `test_production_model.py` | 8 unit tests for timeline IR, all `configs/*.json`, validation rules, capability registry, fallbacks, and collage catalog audit. | **8/8 PASS** |
| `test_smart_director.py` | 6 unit tests for zero adjacent repetition, close-beat polarity guard, brand-token-only check, determinism, QA audit, and `director.plan_storyboard` integration on `configs/pro-reading.json`. | **6/6 PASS** |

---

## 2. Exact Verification Run Before Opening PR on GitHub

```bash
# 1. Create a feature branch (never push directly to main)
git checkout -b feat/autonomous-engine-phase1-2

# 2. Run full CI test suite (including Playwright & ffmpeg!)
CI=true python3 -m py_compile *.py
node --check templates/collage.js
CI=true python3 -m unittest discover -s . -p 'test_*.py' -v

# 3. Verify brand & hard rules are untouched
git diff --stat lib/readersmix-logo.svg templates/brand.css caption_prompt.txt .github/workflows/render.yml
# Expect: empty diff!
```

---

## 3. Why Current Videos Still Look Repetitive & Exact Fix Roadmap

The architecture above eliminates *structural* repetition (layouts, polarities, camera, transitions). To achieve **true studio-grade variety** (on par with bespoke paper-collage reels), Codex should implement these next stages in order:

### Stage 2B — Wire `data-polarity` & Real Paper Transitions into CSS/World Renderer
- Add CSS rules in `templates/v4_world.css` (NOT `brand.css`!) styling `.paper-world[data-polarity="ink|chalk|deep|accent|mid"]` strictly using existing `--brand-*` CSS variables.
- Add real procedural transitions (`tear`, `iris`, `ribbon`, `stamps`, `wipe_rtl`) between beats driven by `beat.art_direction.transition`.
- Emit `timeline_v2.json` as an **additional** optional artifact inside `engine.py` (never removing or renaming any existing `job-{job_id}` release files).

### Stage 3 — Replace Emoji-Style Cutouts with Curated Editorial Photo Library
- **Root cause of "generic" look:** `assets/collage/cutouts/` currently contains 39 FluentUI 3D emoji icons (`open-book`, `brain`, `light-bulb`, etc.). They read like emojis, not archival editorial photography.
- **Zero-cost, license-safe fix:**
  1. Expand `assets/collage/catalog.json` with high-contrast monochrome CC0/Public Domain archival cutouts (Unsplash/Wikimedia Commons Public Domain, processed to transparent PNG with crisp edges, fine grain, and SHA-256 pinned in `catalog.json`).
  2. Add Arabic semantic tags + category grouping (`history`, `science`, `mind`, `books`, `society`, `tech`, `geography`).
  3. Keep `collage.audit_catalog()` passing 100% with zero network calls during render.

### Stage 4 — Performance & PR #43 Gate (Evidence from Real 2-vCPU Benchmarks)
Measured on a 2-vCPU software-rasterized Chromium runner (1080×1920, 30 fps, 1027 frames / 34.2s):
- **PNG single-worker pipe:** exceeded 10 minutes (bottleneck: PNG compression + base64 transfer).
- **2 parallel workers + JPEG `q=0.94` (`image2pipe -vcodec mjpeg`):** completed **1027 frames in ~4m 17s**!
- **Final encode:** `-c:v libx264 -preset medium -crf 23 -maxrate 6M -bufsize 12M -pix_fmt yuv420p -colorspace bt709` reduced file size from **133 MB → 26 MB** with sharp mobile playback.
- **Rule for PR #43:** Keep ONLY changes that reduce end-to-end wall time or peak RAM on `tests/benchmark_render_qc.py` without degrading visual quality or breaking codecs. Do **not** add Rust/PyO3 until profiling proves a Python CPU kernel exceeds browser capture + FFmpeg cost.

### Stage 5 — Audio Mastering Standards
- Voiceover is always the master timeline clock (single voice per reel, zero mixed voices).
- Synthesize/place subtle paper, whoosh, thump, and impact SFX on transitions and keyword reveals (`sfxkit` pattern: peak-aligned swishes, never masking spoken syllables).
- Optional music bed only (commercial-safe local library or user-disabled), ducked **-18 dB** under speech.
- Final master: **-14 LUFS** integrated loudness, **-1.5 dBTP** true peak, 48 kHz AAC 192 kbps.

### Stage 6 — Automated Visual QA Gate (No Infinite Re-render Loops)
- Compare real MP4 contact sheets before/after across at least 3 distinct topics.
- Reject/auto-repair (max 1 bounded retry) only on concrete defects: blank frames, frozen frames, text outside safe zone, repeated adjacent `polarity/layout/transition/camera_move`, or unsupported numbers.

### Stage 9 — Android App Update (ONLY After Engine Stages 2B–6 Stabilize)
- Update the existing `android/` app (Kotlin + Jetpack Compose, Arabic RTL + English, same `applicationId = "com.readersmix.reels"` and same signing certificate).
- Keep topic input → auto-produce as the simplest primary flow; keep advanced options (music off, style preset, voice) collapsible.
- Preserve backward compatibility for saved jobs and `job-{job_id}` release assets.
- Bump both `versionCode` (+1) and `versionName` (`X.Y.Z`) in `android/app/build.gradle.kts`.
- Keep GitHub PAT user-entered in `EncryptedSharedPreferences` only (never embedded, never plaintext fallback).

---

## 4. Reference Video Style Checklist ("Collage World" Level Quality)
When tuning visual quality against a benchmark reel:
- Movement in the very first frame + hero headline inside 0.25s.
- New visual cut every **1.5–3.5 seconds**, locked to spoken keywords.
- Alternating background polarity on every adjacent scene (`ink → chalk → deep → accent → mid`).
- Every scene has continuous gentle camera drift + subtle breathing motion (zero dead frames).
- Accent green strictly reserved for focal ring/sun, hero keyword, or seal — never flooding the whole frame.
- Hard cutout bottoms (waist, rooftops, mountains) always anchored behind a foreground torn paper strip, ground edge, or open book.
- One memorable mid-video surprise beat (e.g., broken chain snapping on the verb, book opening into landmarks, ticking clock hands, or film-strip callback using actual rendered scene thumbnails).
