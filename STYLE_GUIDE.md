# Readers Mix — Pro Reels Style Guide (v3, 2025–2026)

This guide defines the visual, pacing, typography, and audio standards adopted by `readersmix-engine-v3` to elevate output from minimal flat graphics to high-retention short-form Reels/Shorts/TikTok videos for **Readers Mix** (`@readersmix` · `readersmix.com`).

## 1. The 0–1 Second Hook
- **Frame 0 is never blank.** The hook headline, primary visual, and motion start immediately at `t = 0.00s`.
- **Instant visual punch:** Camera starts with a crisp punch-in zoom (`1.14 → 1.0`) paired with a deep bass hit / impact SFX.
- **Curiosity or clear promise:** Short 3–6 word Arabic hook with one highlighted power word in brand neon green (`#7FE35A`).

## 2. Pacing & Voice-Driven Rhythm
- **Voiceover drives the edit:** Arabic neural narration (`edge-tts`, key-less) provides exact `WordBoundary` timestamps so every scene cut and caption word locks to speech.
- **Cuts every 2–4 seconds on idea boundaries:** Never hold a static frame. Every scene has continuous micro-motion (Ken Burns zoom/pan on photos, drifting particles/grid, subtle camera breathing, and emphasis punch-ins).
- **Ideal duration:** 25–40 seconds per reel (high completion rate + loopability).

## 3. Kinetic Word-by-Word Captions (Arabic RTL)
- **Chunk size:** 2–4 words per phrase (never a paragraph wall).
- **Typography:** `Cairo` Black/ExtraBold (`800–900`), 64–74px, high-contrast white (`#FFFFFF`) with crisp dark outline + heavy drop shadow so captions read clearly over any photo.
- **Active word emphasis:** The currently spoken word scales up (`1.08×`) and switches to brand neon green (`#7FE35A`) with a subtle glow pill/shadow.
- **Safe zone:** Centered horizontally (margins ≥ 70px, clearing right-side Reels/TikTok buttons), positioned in the lower-middle safe band (`y ≈ 1260–1460px` on 1080×1920).

## 4. Visual Depth & Scene Variety (`pro` template)
Every scene combines 4 layers: **Graded Background** (CC0/CC-BY photo with Ken Burns + emerald/dark cinematic grade, or animated procedural canvas) → **Atmospheric FX** (particles, light sweep, subtle grid) → **Hero Content** → **UI & Captions** (top progress bar, subtle watermark, karaoke captions).

Supported scene types:
1. `hook` — Giant kinetic hook headline + category pill + dramatic zoom-in.
2. `image` — Full-bleed graded b-roll photo with Ken Burns + parallax floating keyword card.
3. `stat` — Oversized animated counter/stat (`3×`, `70%`, `10 دقائق`) with glowing ring/bar.
4. `compare` — Split Myth vs Truth / Wrong vs Right cards (coral `#FF6B6B` vs neon green `#7FE35A`).
5. `checklist` — Staggered glassmorphic rows that check off progressively with subtle pop/tick SFX.
6. `quote` — Editorial spotlight glass card with oversized quote accent and highlighted phrase.
7. `icon` — Large glowing icon/emoji centerpiece with spring pop, radial pulse rings, and bold headline.
8. `cta` — Branded Readers Mix lockup (concentric-arc logo, `@readersmix`, `readersmix.com`, follow pill) with a loop-friendly ending frame.

## 5. Transitions
Varied per scene cut to maintain visual momentum without clutter:
- `zoom_blur` — Fast punch-in zoom + blur handoff
- `whip_left` / `whip_right` — Directional horizontal whip pan with motion blur
- `flash` — Brief emerald/white light-leak flash across the cut
- `glitch` — Subtle RGB split + slice jitter (150ms)
- `light_leak` — Soft radial lens flare sweep

## 6. Sound Design & Mix
- **Transitions:** Automatic `whoosh` on every cut (varied pitch & stereo pan).
- **Emphasis:** `bass_hit` on hook, `impact` on punch-ins, `riser` before big reveals/stats/CTA, subtle `pop`/`tick` on checklist items and key highlights.
- **Music beds (free, royalty-free):** Synthesized via FluidSynth (`FluidR3_GM.sf2`) in 3 moods: `cinematic`, `upbeat`, `tension`, or user-supplied MP3/WAV.
- **Sidechain ducking:** Music smoothly ducks ~10 dB underneath voiceover and swells slightly during pauses.
- **Delivery loudness:** Two-pass `loudnorm` targeting **-14 LUFS** / **-1.5 dBTP** (standard for Reels/TikTok/Shorts).

## 7. Brand Identity & Phone-Friendly Export
- **Palette:** Neon green `#7FE35A`, emerald glow `rgba(127,227,90,0.45)`, deep charcoal-emerald `#0B1A0E → #050805`, crisp white `#FFFFFF`, coral accent `#FF6B6B` for negatives, warm gold `#F3C64B` for secondary accents.
- **Export:** 1080×1920, H.264 High Profile, `yuv420p`, `bt709`, `+faststart`, AAC 192k, CRF 21–22 (30fps default, 60fps optional) — crisp on mobile while staying compact (~3–8 MB for 30s) for easy Android download.
