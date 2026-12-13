"""Inspect string fields of the frozen Qdrant snapshot without loading pickled objects."""
from pathlib import Path
import sqlite3
import pickletools
import sys

sys.stdout.reconfigure(encoding="utf8")
root=Path(__file__).resolve().parents[2]
db=next((root/"scratch/readiness-ir/index").rglob("storage.sqlite"))
with sqlite3.connect(db.as_uri()+"?mode=ro",uri=True) as conn:
    passages={}
    for (blob,) in conn.execute("select point from points order by id"):
        strings=[a for _,a,_ in pickletools.genops(blob) if isinstance(a,str)]
        passages[strings[strings.index("id")+1]] = strings[strings.index("text")+1]
assert len(passages)==197
if __name__=="__main__":
    import re
    for k,v in passages.items():
        m=re.search(sys.argv[1],v,re.I)
        if m:
            print(k[:8]," ".join(v[max(0,m.start()-42):m.end()+106].split()))
