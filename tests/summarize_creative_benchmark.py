"""Summarize identical-input A/B evidence without claiming an aesthetic score."""
import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps

root=Path(sys.argv[1])
topics=("science","education","story","technology")
sheet=Image.new("RGB",(940,4*390+46),"#111a16")
draw=ImageDraw.Draw(sheet)
draw.text((26,16),"BASELINE (left)     /     CREATIVE BRAIN (right)",fill="white")
summary={}
for row,topic in enumerate(topics):
    y=46+row*390
    draw.text((12,y+5),topic.upper(),fill="#b8e8ca")
    summary[topic]={}
    for col,version in enumerate(("before","after")):
        folder=root/version/topic
        r=json.loads((folder/"report.json").read_text())
        d=r["pixel_diagnostics"]
        summary[topic][version]={
            "plan_s":r["plan_s"],"capture_s":r["capture_s"],"encode_s":r["encode_s"],
            "sampled_tree_rss_mib":r["sampled_tree_rss_mib"],
            "layout_warnings":[x for x in r["layout_qc"] if len(x)>1 and x[1]!="PASS"],
            "low_detail":d["low_detail"],"near_duplicates":d["near_duplicates"],
            "beats":r["beats"]}
        for i in range(2):
            im=ImageOps.contain(Image.open(folder/f"scene-{i+1}.png").convert("RGB"),(218,350))
            sheet.paste(im,(12+col*468+i*230,y+24))
sheet.save(root/"contact.jpg",quality=90)
(root/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2))
print(json.dumps(summary,ensure_ascii=False))
