"""Actual engine render; compare byte vs legacy float QC on identical encoded pixels."""
import json,resource,subprocess,sys,tempfile,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def child(path,mode):
    import qc
    start=time.perf_counter()
    fr=qc.frames(path)
    if mode=="legacy":
        fr=fr.astype(float)
    decoded=time.perf_counter()
    f0=fr[0]
    x=fr[:6].astype(np.int16) if fr.dtype==np.uint8 else fr[:6]
    vals=[float(f0.std()),float(np.abs(np.diff(x,axis=0)).mean()),
          float((fr[:,:60,:]>200).mean()),float((fr[:,388:,:]>200).mean()),
          float((fr[:,250:385,245:]>200).mean())]
    print(json.dumps({"mode":mode,"dtype":str(fr.dtype),"frames":len(fr),"bytes":fr.nbytes,
                      "decode_s":decoded-start,"total_s":time.perf_counter()-start,
                      "peak_python_rss_mib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
                      "metrics":vals}))

def main():
    import engine,styles,scene_engine
    out=ROOT/"render-performance"
    out.mkdir(exist_ok=True)
    lines=["كيف يتعلم العقل","القراءة تساعد على الفهم","راجع المعلومة","تابعنا للمزيد"]
    cfg={"name":"performance-fixture","template":"pro","style":"auto","title":"التعلم",
         "fps":30,"scenes":[{"type":"cta" if i==3 else "image","title":t,"narr":t,"dur":3}
                             for i,t in enumerate(lines)]}
    styles.resolve_style_runtime(cfg,download_fonts=False,root_dir=ROOT)
    scene_engine.sync_scene_timings(cfg)
    started=time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        raw,_,_,layout=engine.render(cfg,Path(tmp),workers=2)
        # Decode a 36-second repeated fixture to expose allocation cost; no
        # claim that repetition is a full real production scenario.
        clip=out/"rendered-fixture.mp4"
        subprocess.run(["ffmpeg","-v","error","-y","-stream_loop","2","-i",str(raw),"-c","copy",str(clip)],check=True)
        render_s=time.perf_counter()-started
    runs={}
    for mode in ("legacy","compact"):
        runs[mode]=[json.loads(subprocess.run([sys.executable,__file__,"--child",str(clip),mode],
                    capture_output=True,text=True,check=True).stdout) for _ in range(3)]
    for old,new in zip(runs["legacy"],runs["compact"]):
        np.testing.assert_allclose(old["metrics"],new["metrics"],rtol=0,atol=1e-12)
        assert old["bytes"]==8*new["bytes"]
    report={"scope":"actual Chromium/FFmpeg rendered silent fixture repeated three times; identical decode inputs; no production speech claim",
            "render_wall_s":render_s,"capture_profile":layout["capture_profile"],"runs":runs,
            "results_equivalent":True}
    (out/"report.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report))

if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="--child":child(Path(sys.argv[2]),sys.argv[3])
    else:main()
