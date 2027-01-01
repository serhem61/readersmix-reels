"""Manual Actions acceptance: one real production take, one render, two audio mixes."""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import audio
import engine
import media
import qc
from playwright.sync_api import sync_playwright
from visual_preflight import preflight


def main():
    out = ROOT / "audio-review"
    out.mkdir(exist_ok=True)
    lines = [
        "هل تتذكر ما تقرأ؟",
        "اكتب الفكرة من ذاكرتك.",
        "ثم افتح الكتاب وقارن.",
        "تابعنا للمزيد.",
    ]
    config = dict(name="reading-review", template="pro", title="كيف تتذكر ما تقرأ؟",
                  style="auto", requested_style="auto", voice_tts="pro", sfx="soft",
                  fps=30, music="ambient", crf=23,
                  scenes=[dict(type="cta" if i == len(lines)-1 else "image", title=line, narr=line)
                          for i, line in enumerate(lines)])
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        path = folder / "config.json"
        path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
        cfg = engine.prepare_config(path, run_voice=True)
        tts = cfg["_tts"]
        voice = tts.get("voice_engine")
        if voice not in {"gemini_tts", "edge_fallback", "edge_tts"}:
            raise RuntimeError("Arabic production narration required")
        print(f"::notice::Production voice engine {voice}")
        preflight(cfg, engine._open_page, sync_playwright)
        raw, events, cfg, layout = engine.render(cfg, folder, workers=2)
        engine.export_timeline(cfg, out)
        report = {"engine": voice, "voice": tts.get("voice"), "script": lines, "mixes": {}}
        if cfg.get("_attributions"):
            media.write_attribution(cfg["_attributions"], out / "ATTRIBUTION.txt")
        for mode in ("ambient", "none"):
            cfg["music"] = mode
            wav = folder / "mix.wav"
            audio.build(events, cfg, wav)
            stats = dict(audio.LAST_MIX_STATS)
            if (mode == "none" and stats) or (mode == "ambient" and stats.get("duck_db") != -18):
                raise RuntimeError(f"Unexpected music state for {mode}")
            target = out / f"reading-{mode}.mp4"
            engine.post(raw, wav, target, cfg)
            info, loudness, peak, checks = qc.check(target, cfg, layout_data=layout)
            checks, repair = engine.repair_audio_qc(target, wav, cfg, layout, checks)
            if repair["accepted"]:
                info, loudness, peak, checks = qc.check(target, cfg, layout_data=layout)
            for name, status, detail in checks:
                if status == "FAIL":
                    print(f"::error::{mode} {name} {str(detail)[:240]}")
            report["mixes"][mode] = dict(format=info, lufs=loudness, true_peak_dbtp=peak,
                                         mix=stats, checks=checks, audio_repair=repair)
            print(f"::notice::{mode} {loudness} LUFS {peak} dBTP, duck={stats.get('duck_db','off')}")
        (out / "audio-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                                encoding="utf-8")
        for mode, mix in report["mixes"].items():
            if abs(mix["lufs"]+14) > .5 or mix["true_peak_dbtp"] > -1.5 or qc.has_failures(mix["checks"]):
                raise RuntimeError(f"Review {mode} QC report")


if __name__ == "__main__":
    main()
