# Render performance / independent baseline

Scope: branch from main; no changes to Android, workflow_dispatch inputs, release assets, visual quality, codecs, or narration. Creative Brain PR #33 remains a separate workstream. Existing runner caches .cache; no new dependency.

Observed bottleneck candidate: qc.frames widened grayscale bytes to float64 before all tests. Store uint8 instead and widen the first six frames to int16 for motion subtraction. Existing thresholds are unchanged. Test on same decoded footage, not different resolution/codec. Measure worker seek, screenshot and pipe wall times separately; worker sums overlap and must not be interpreted as elapsed end-to-end time.

Rust gate: no Rust build until measured profile establishes a CPU kernel large enough to matter versus browser capture and FFmpeg. NumPy is already native code; changing it to Rust without a benchmark is unjustified. Future candidate: compare release PyO3/maturin build with locked dependencies against exact byte metrics, end-to-end time, memory and runner minutes; keep Python fallback.

Initial reference decisions (no upstream code installed):
- Motion Canvas / HyperFrames / GSAP Skills: deterministic seek, explicit timing, reusable motion curves rather than real-time playback. Existing setT is the authority.
- Konva: consider layer caching after capture profiling; do not introduce a second canvas scene graph without evidence.
- Manim: scientific mathematical recipes, not a second Python video renderer.
- Three.js: consider limited pre-approved geometries; software WebGL cost must be measured on CPU runner.
- Lottie Web: frame seek of audited local animation JSON; no arbitrary expressions, URLs or imported assets without license review.
- resvg: static SVG rasterizer, not equivalent to animated HTML/Canvas/Arabic CSS; benchmark only isolated static assets.
- Video Director, Video Shotcraft, iArt Motion Skills, Make Awesome Video: shot intent, continuity, audio placement, still/frame inspection and comparison. Architectural reference only, no automatic installers, code or audio copied.

Sources: https://github.com/motion-canvas/motion-canvas ; https://github.com/heygen-com/hyperframes ; https://github.com/konvajs/konva ; https://github.com/ManimCommunity/manim ; https://github.com/mrdoob/three.js ; https://github.com/airbnb/lottie-web ; https://github.com/linebender/resvg ; https://github.com/greensock/gsap-skills ; https://github.com/SallyRS/video-director ; https://github.com/louiseliu/hyperFrames-video-shotcraft ; https://github.com/iart-ai/motion-skills ; https://github.com/NewTurn2017/make-awesome-video ; https://github.com/PyO3/pyo3 ; https://github.com/PyO3/maturin .

Full Android device-to-GitHub test is a separate acceptance gate. Do not disclose the device PAT or send it to CI. Existing JVM tests are not proof of live device authentication. Repo AGENTS.md identifies repository as public; confirm actual visibility and Actions usage before asserting billing.
