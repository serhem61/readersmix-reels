"""Opt-in CPU-only visual-semantic screen. Never imported by production."""
import argparse, base64, json, os, re, statistics, subprocess, time, urllib.request, urllib.error, resource
from pathlib import Path

def main():
    p=argparse.ArgumentParser()
    for arg in ("server","model","projector","fixtures","output"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    report={"admitted":False,"status":"started","scope":"8 synthetic labeled image-text pairs; not production validation","cases":[]}
    def save():
        (a.output/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    save()
    descriptions={"science":"البندول يتأرجح","education":"الاسترجاع النشط بدلا من قراءة الكتاب","story":"الطائر يطير","technology":"تشفير بيانات الهاتف"}
    order=list(descriptions)
    # Only the loopback endpoint is reachable by the Python client; no API keys.
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    url="http://127.0.0.1:18764"
    process=None
    started=time.monotonic()
    try:
        with (a.output/"server.log").open("w") as log:
            process=subprocess.Popen([str(a.server.resolve()),"-m",str(a.model.resolve()),"--mmproj",str(a.projector.resolve()),
              "--host","127.0.0.1","--port","18764","--no-mmproj-offload","-ngl","0","-t","2","-c","4096","--parallel","1"],
              stdout=log,stderr=subprocess.STDOUT)
            deadline=time.monotonic()+75
            while time.monotonic()<deadline:
                if process.poll() is not None:
                    raise RuntimeError("local server exited")
                try:
                    with opener.open(url+"/health",timeout=2) as r:
                        if r.status==200: break
                except (OSError,urllib.error.URLError): pass
                time.sleep(1)
            else: raise TimeoutError("local server startup")
            report["startup_s"]=round(time.monotonic()-started,3)
            for i,topic in enumerate(order):
                raw=(a.fixtures/topic/"hero.jpg").read_bytes()
                image="data:image/jpeg;base64,"+base64.b64encode(raw).decode("ascii")
                for label,target in (("MATCH",topic),("MISMATCH",order[(i+2)%4])):
                    prompt="Does this illustration visually depict the Arabic narration below? Judge the visible image only. Answer exactly MATCH or MISMATCH.\n"+descriptions[target]
                    payload={"messages":[{"role":"user","content":[{"type":"image_url","image_url":{"url":image}},{"type":"text","text":prompt}]}],"max_tokens":16,"temperature":0}
                    tick=time.monotonic()
                    req=urllib.request.Request(url+"/v1/chat/completions",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
                    try:
                        with opener.open(req,timeout=22) as response:
                            result=json.load(response)["choices"][0]["message"]["content"]
                        answer=str(result).strip().upper().rstrip(".")
                        if answer not in ("MATCH","MISMATCH"): answer="INVALID"
                    except (OSError,ValueError,KeyError,IndexError) as exc:
                        answer="ERROR"
                    report["cases"].append({"image":topic,"text":target,"expected":label,"answer":answer,"latency_s":round(time.monotonic()-tick,3)})
                    save()
            report["status"]="completed"
    except Exception as exc:
        report["status"]="unavailable"
        report["error"]=str(exc)[:500]
    finally:
        if process is not None:
            process.terminate()
            try: process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill();process.wait()
        report["peak_child_rss_mib"]=round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss/1024,2)
        n=sum(x["answer"]==x["expected"] for x in report["cases"])
        report["correct"]=n
        report["total"]=len(report["cases"])
        report["elapsed_s"]=round(time.monotonic()-started,3)
        report["max_latency_s"]=max((x["latency_s"] for x in report["cases"]),default=None)
        report["screen_pass"]=bool(report["status"]=="completed" and report["total"]==8 and n>=7 and report["max_latency_s"]<=22 and report["peak_child_rss_mib"]<=5120)
        save()
        print(json.dumps(report,ensure_ascii=False))

if __name__=="__main__":
    main()
