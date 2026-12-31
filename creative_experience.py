"""Local, privacy-minimized creative experience ledger. No narration or media."""
from __future__ import annotations
from contextlib import closing
import hashlib
import sqlite3
from pathlib import Path

from visual_preflight import TARGETS


def record_experience(path, job_key, report):
    """Deduplicate per job and visual variant; record measured fit outcomes only."""
    rows=[]
    for item in report:
        if item.get("visual") not in TARGETS or type(item.get("accepted")) is not bool:
            continue
        index=item.get("beat")
        if type(index) is not int or not 0<=index<1000:
            continue
        key=hashlib.sha256(f"{job_key}:{index}:{item['visual']}".encode()).hexdigest()
        rows.append((key,item["visual"],int(item["accepted"])))
    if not rows:
        return 0
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(path,timeout=5)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS fit_outcome (id TEXT PRIMARY KEY, visual TEXT NOT NULL, accepted INTEGER NOT NULL CHECK(accepted IN (0,1)))")
        before=db.total_changes
        db.executemany("INSERT OR IGNORE INTO fit_outcome VALUES (?,?,?)",rows)
        return db.total_changes-before


def summarize_experience(path):
    path=Path(path)
    if not path.is_file():
        return {}
    with sqlite3.connect(path,timeout=5) as db:
        rows=db.execute("SELECT visual,COUNT(*),SUM(accepted) FROM fit_outcome GROUP BY visual").fetchall()
    return {visual:{"attempts":count,"accepted":accepted} for visual,count,accepted in rows}
