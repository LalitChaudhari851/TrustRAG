"""Run frozen fixtures against baseline or current source through the real API."""
from pathlib import Path
import hashlib, io, subprocess, tempfile, zipfile
import json, os, sys, shutil
from types import SimpleNamespace
from dotenv import load_dotenv
here=Path(__file__).resolve().parent
root=here.parents[1]
load_dotenv(root/".env")
os.environ.update(AUTH_MODE="apikey",ENABLE_EVAL_TRACE="true",RATE_LIMIT_PER_MINUTE="240/minute")
for rel,h in json.loads((here/"frozen.json").read_text()).items():
    assert hashlib.sha256((root/rel).read_bytes().replace(b"\r\n",b"\n")).hexdigest()==h
arm=sys.argv[1]
assert arm in ("baseline","candidate","offline","stress")
if arm=="baseline":
    checkout=tempfile.mkdtemp(dir=root/"scratch")
    archive=subprocess.check_output(["git","archive","--format=zip","2ff424c","app"],cwd=root)
    zipfile.ZipFile(io.BytesIO(archive)).extractall(checkout)
    sys.path.insert(0,checkout)
    import app
source=here.parent/"post_migration_20261212/measure.py"
code=source.read_text(encoding="utf8")
definitions=code[:code.index("parser = argparse")] + code[code.index("current = ContextVar"):code.index("with run.TestClient(observed_app)")]
# Capture only the provider's machine-readable error class, never its body.
definitions=definitions.replace('item["error"]=type(exc).__name__','''item["error"]=type(exc).__name__
            item["status"]=getattr(exc,"status_code",None)
            if getattr(exc,"code",None)=="json_validate_failed":
                item["validation_failed"]=True''')
definitions=definitions.replace('row.update(sources=', '''row["outcome"]=data.get("outcome")
        row["detail_code"]=(data.get("detail") or {}).get("code") if isinstance(data.get("detail"),dict) else None
        row.update(sources=''')
exec(compile(definitions,str(source),"exec"))
base=run.TMP
with run.TestClient(observed_app) as api:
    for name in sys.argv[2:]:
        args=SimpleNamespace(cohort=name)
        run.TMP=base/name
        run.TMP.mkdir()
        run.HERE=here/arm/name
        run.HERE.mkdir(parents=True,exist_ok=True)
        fixture=here/"meridian.json" if name=="meridian" else here.parent/"engineering_20261213"/"final"/name/"fixture.json"
        shutil.copyfile(fixture,run.HERE/"fixture.json")
        run.FIX=json.loads(fixture.read_text())
        run.CASES=run.FIX["cases"]
        cases={c["id"]:c for c in run.CASES}
        run.settings.QDRANT_COLLECTION=name
        info=run.build()
        assert not info["missing_sources"]
        if arm=="stress":
            from stress import benchmark
            benchmark(run,observed_app)
            continue
        if arm!="offline":
            live(api)
        with run.TestClient(observed_app,client=("127.0.0."+str(sys.argv.index(name)),50000)) as local:
            # Capture the actual final chunk spans, including same-document joins.
            original=run.pipeline.format_evidence
            spans=[]
            def capture(docs):
                spans.append([dict(source=d["source"],id=str(d["id"]),content=d["content"][:4000]) for d in docs])
                return original(docs)
            from unittest.mock import patch
            with patch.object(run.pipeline,"format_evidence",capture):
                run.offline(local,info)
            rows=json.loads((run.HERE/"retrieval.json").read_text())["rows"]
            evidence=iter(spans)
            cards={}
            for r in rows:
                docs=next(evidence) if r["final"] else []
                assert [d["source"] for d in docs]==r["final"]
                cards[r["id"]]=docs
            run.save("cards",cards)
        if arm=="candidate" and name=="alder":
            with run.TestClient(observed_app,client=("127.0.0.22",50000)) as controls:
                extended.policy(controls)
                extended.load_test(controls)
        if arm=="candidate" and name=="meridian":
            from stress import benchmark
            benchmark(run,observed_app)
