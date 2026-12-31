"""Offline real synthesized Arabic speech acceptance; no API keys or user voice data."""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import audio
import director
import engine
import gemini_tts
import qc
import scene_engine
import styles
import tts
from timeline_audit import timeline_words, check_timeline
from visual_preflight import preflight

OUT=ROOT/"arabic-acceptance"
SR=24000
LINES=["البندول يتأرجح، والمكعب يدور","الاسترجاع النشط بدلا من قراءة الكتاب","الطائر يطير ثم يهبط","تشفير بيانات الهاتف","تابعنا للمزيد"]

def main():
    OUT.mkdir(exist_ok=True)
    started=time.monotonic()
    cfg={"name":"arabic-acceptance","template":"pro","title":"تجارب تعليمية","style":"auto",
         "requested_style":"auto","style_seed":"arabic-acceptance-v1","fps":30,"music":False,"sfx":False,
         "scenes":[{"type":"cta" if i==len(LINES)-1 else "image","title":line,"narr":line}
                   for i,line in enumerate(LINES)]}
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        chunks=[];timings=[];cursor=0
        for i,line in enumerate(LINES):
            source=tmp/f"speech{i}.wav"
            subprocess.run(["espeak-ng","-v","ar","-s","155","-w",str(source),line],
                           check=True,timeout=15,capture_output=True)
            decoded=subprocess.run(["ffmpeg","-v","error","-i",str(source),"-f","f32le","-ac","1","-ar",str(SR),"-"],
                                   check=True,capture_output=True,timeout=15)
            sig=np.frombuffer(decoded.stdout,dtype=np.float32).copy()
            sig,_=tts._trim_silence(sig,sr=SR)
            if len(sig)<SR*.3 or np.sqrt(np.mean(sig**2))<.002:
                raise RuntimeError("synthetic narration missing")
            lead=np.zeros(int(.08*SR),np.float32)
            tail=np.zeros(int(.24*SR),np.float32)
            chunk=np.concatenate([lead,sig,tail])
            dur=len(chunk)/SR
            words=gemini_tts.align_words_to_audio(sig,line,sr=SR,t_offset=cursor+.08)
            timings.append({"index":i,"start":round(cursor,3),"end":round(cursor+dur,3),
                            "dur":round(dur,3),"words":words,"timing_source":"audio_estimated"})
            chunks.append(chunk);cursor+=dur
        wav=tmp/"voice.wav"
        tts._write_wav_mono(wav,np.concatenate(chunks),sr=SR)
        cfg["voice"]=str(wav)
        cfg["_tts"]={"scenes":timings,"total_dur":round(cursor,3),"voice_engine":"espeak_ng_test_only"}
        cfg["_tts"]["words"]=timeline_words(cfg["_tts"])
        cfg["captions"]=[p for s in timings for p in tts.chunk_captions(s["words"])]
        styles.resolve_style_runtime(cfg,download_fonts=False,root_dir=ROOT)
        scene_engine.sync_scene_timings(cfg)
        cfg["_voice_env"]=audio.compute_voice_envelope(wav,fps=30)
        fit=preflight(cfg,engine._open_page,sync_playwright)
        raw,events,cfg,layout=engine.render(cfg,tmp,workers=2)
        final=OUT/"arabic-preview.mp4"
        engine.post(raw,wav,final,cfg)
        info,lufs,tp,checks=qc.check(final,cfg,layout_data=layout)
        audit=check_timeline(cfg,info["dur"])
        # Verify encoded stream duration against decoded speech, not assumed timing.
        streams=json.loads(subprocess.run(["ffprobe","-v","error","-show_streams","-of","json",str(final)],
                                          capture_output=True,text=True,check=True).stdout)["streams"]
        av={s["codec_type"]:float(s["duration"]) for s in streams if s["codec_type"] in ("audio","video")}
        report={"scope":"offline synthesized Arabic QA voice; estimated word boundaries; not production speech accuracy",
                "voice":"espeak-ng ar (test only)","audio_s":round(cursor,3),"encoded_stream_duration_s":av,
                "av_duration_difference_s":round(abs(av["video"]-av["audio"]),4),
                "elapsed_s":round(time.monotonic()-started,3),"format":info,"lufs":lufs,"true_peak":tp,
                "checks":checks,"timeline_audit":audit,"visual_fit":fit}
        (OUT/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
        print(json.dumps(report,ensure_ascii=False))
        if abs(av["video"]-av["audio"])>0.10 or abs(av["video"]-cursor)>0.10:
            raise AssertionError("encoded A/V duration drift")
        if any(status!="PASS" for _,status,_ in audit):
            raise AssertionError("word timeline coverage regression")
        if any(status=="FAIL" for name,status,_ in checks if name in {"format","color range (limited yuv420p)","loudness -15.5..-12.5 LUFS","true peak <= -1.0 dBTP"}):
            raise AssertionError("encoded media quality regression")

if __name__=="__main__":
    main()
