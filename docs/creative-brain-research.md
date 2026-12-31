# Creative Brain design review (2026-12-31)

Original implementation in Readers Mix; no upstream executable code from the four reference projects copied. Existing Python/Chromium/FFmpeg and the single writer call remain authoritative.

| Reference and inspected revision | Adopted architecture | Deliberately excluded |
|---|---|---|
| Code2Video c0a7cfe8dca1d7877c89da0036fe0232291a0e5a, src/agent.py, README | Separate narrative planning, trusted execution, bounded feedback and baseline retention; compare rendered artifacts and efficiency | Generated arbitrary code, multi-agent paid LLM/VLM calls |
| HyperFrames 55c9292a833dfe36bfc8c906b252c5450185b479, README, docs/studio/timeline.mdx | Explicit clip timing, reusable local components, deterministic seek and preview; use existing setT(t) | A second Chromium/FFmpeg engine or automatic catalog installation |
| OpenMontage cdf36a075870201b164c1d865c00dbf7243c9ac0, README, skills/meta/reviewer.md | Distinguish capabilities, assets, orchestration and evidence-based checks | AGPL-3.0 code, instructions, prompts, automatic skill download; architectural reference only |
| TheoremExplainAgent e9ece5db7756b6ded8a812eceeb936cfd02aae21, src/core/video_planner.py, README | Map narrated spans to teaching intent, visual implementation, timing and separate evaluation | API-based multi-stage inference and arbitrary Manim code |
| Qwen/Qwen3-VL-4B-Instruct-GGUF + llama.cpp | Candidate local VLM (Q4_K_M 2.5 GB + Q8 projector 454 MB on official model card); separate CPU benchmark, advisory only | Automatic model downloads or production dependency before demonstrated accuracy, RAM and latency |

Sources: https://github.com/showlab/Code2Video ; https://github.com/heygen-com/hyperframes ; https://github.com/OpenMontageInc/OpenMontage ; https://github.com/TIGER-AI-Lab/TheoremExplainAgent ; https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct-GGUF ; https://github.com/ggml-org/llama.cpp/blob/master/docs/multimodal.md .

## Current boundaries
- Actual SVG and canvas renderers are reused; new composition recipes remain allowlisted. No unrestricted executable content from the LLM.
- Natural Earth land only, public domain, pinned source and original GeoJSON stored. Global low-resolution map, not political borders, arbitrary routes or navigation.
- Pendulum is an illustrative dimensionless ideal nonlinear model; no measured quantities or period are claimed. Cube is a real 3D vertex projection, not a general 3D engine.
- Local character fallback requires a narrow explicit subject/action phrase; unknown subjects remain SVG. Manual styles preserved; closing logo remains SVG.
- Geometric and pixel checks are not semantic human evaluation or retention measurement. A local model is not yet benchmarked/admitted.
- Existing Android output and voice pipeline unchanged. No new runtime dependency or paid API.

## Measured local VLM rejection (run 53017516275)
Qwen3-VL-4B Q4_K_M plus Q8 projector, llama.cpp b13871 CPU: 6/8 synthetic pairs correct, peak child RSS 5408.32 MiB, worst latency 12.442 s, total 56.9 s. Screen failed the predeclared accuracy and memory gates. Not admitted; do not add this model to production jobs. This is a small screen, not a comprehensive model ranking.

## Next acceptance gate
Canvas foreground focus is restricted to single unlabeled birds; it is accepted only after measured safe coverage improves at all sampled times, otherwise preserve the original. Arabic narration acceptance uses the distro eSpeak NG executable for temporary synthetic QA narration only (not a replacement for the owner's production TTS). Speech boundaries are estimated from the generated audio, not independently transcribed.
