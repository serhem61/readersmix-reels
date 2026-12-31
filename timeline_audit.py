"""Use existing TTS word spans; distinguish estimated timing from measured duration."""
from __future__ import annotations

import math


def timeline_words(tts):
    if not isinstance(tts,dict):
        return []
    raw=tts.get("words")
    if not isinstance(raw,list) or not raw:
        raw=[w for scene in (tts.get("scenes") or []) if isinstance(scene,dict)
             for w in (scene.get("words") or [])]
    words=[]
    for w in raw:
        if not isinstance(w,dict):
            continue
        try:
            start,end=float(w["start"]),float(w["end"])
        except (KeyError,ValueError,TypeError,OverflowError):
            continue
        text=str(w.get("text") or w.get("word") or "").strip()
        if text and math.isfinite(start) and math.isfinite(end) and 0<=start<end:
            words.append({"text":text,"start":start,"end":end})
    return sorted(words,key=lambda w:(w["start"],w["end"]))


def check_timeline(cfg, media_duration):
    """Metadata/decoded duration consistency, not independent phoneme recognition."""
    words=timeline_words(cfg.get("_tts"))
    if not words:
        return []
    beats=(cfg.get("_v4_storyboard") or {}).get("beats") or []
    caps=cfg.get("captions") or []
    if not beats:
        return []
    eps=1/max(1,float(cfg.get("fps",30)))+.01
    result=[]
    sources={str(sc.get("timing_source") or "unspecified") for sc in ((cfg.get("_tts") or {}).get("scenes") or [])
             if isinstance(sc,dict)}
    result.append(("TTS word timing provenance","PASS",
                   ", ".join(sorted(sources or {"unspecified"}))+"; not independent speech alignment"))
    def covers(row,t):
        try:
            return float(row["start"])-.005<=t<float(row["end"])+.005
        except (KeyError,TypeError,ValueError):
            return False
    missed_beats=sum(not any(covers(b,(w["start"]+w["end"])/2) for b in beats) for w in words)
    missed_caps=sum(not any(covers(c,(w["start"]+w["end"])/2) for c in caps) for w in words)
    last=max(w["end"] for w in words)
    result.extend([
        ("spoken timing covered by storyboard","PASS" if missed_beats==0 else "WARN",
         f"{missed_beats}/{len(words)} timestamped words outside visual beats"),
        ("spoken timing covered by captions","PASS" if missed_caps==0 else "WARN",
         f"{missed_caps}/{len(words)} timestamped words outside captions"),
        ("last word within encoded video","PASS" if last<=media_duration+eps else "WARN",
         f"last timestamp={last:.3f}s; video duration={media_duration:.3f}s"),
    ])
    return result
