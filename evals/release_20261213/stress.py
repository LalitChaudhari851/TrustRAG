"""Provider-isolated workload plus a cold copy/restore drill on fixture data."""
import hashlib
import json
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from unittest.mock import patch

import psutil
from qdrant_client import QdrantClient, models


def benchmark(run, app):
    proc=psutil.Process()
    results=[]
    # New authenticated loopback client per worker. A fixed queue of cases,
    # deterministic provider doubles, real local embedding/index/ranker and ASGI.
    with ExitStack() as stack:
        stack.enter_context(patch.object(run.main,"guard",return_value=(False,None)))
        stack.enter_context(patch.object(run.pipeline,"default_execute_chat",run.stub))
        for width in (2,4):
            clients=[stack.enter_context(run.TestClient(app,client=(f"127.0.0.{width*10+i}",50000)))
                     for i in range(width)]
            begin=time.monotonic()
            cpu=proc.cpu_times()
            def worker(index):
                rows=[]
                while time.monotonic()-begin<60:
                    case=run.CASES[(index+len(rows)*width)%len(run.CASES)]
                    start=time.monotonic()
                    try:
                        r=clients[index].post("/query",json={"q":case["query"]},headers=run.HEAD)
                        status=r.status_code
                        outcome=r.json().get("outcome","error")
                    except Exception as exc:
                        status=0
                        outcome=type(exc).__name__
                    rows.append(dict(id=case["id"],ms=round(1000*(time.monotonic()-start),2),
                                     status=status,outcome=outcome,rss=proc.memory_info().rss))
                return rows
            with ThreadPoolExecutor(width) as pool:
                rows=sum(pool.map(worker,range(width)),[])
            wall=time.monotonic()-begin
            after=proc.cpu_times()
            success=sum(r["status"]==200 and r["outcome"] in ("generated","insufficient_evidence") for r in rows)
            results.append(dict(width=width,n=len(rows),seconds=wall,completed=success,rps=success/wall,
                                cpu_s=after.user+after.system-cpu.user-cpu.system,
                                rss_peak_mib=max(r["rss"] for r in rows)/2**20,
                                ms=run.percentiles([r["ms"] for r in rows]),samples=rows))
            run.save("stress",results)
    name=run.settings.QDRANT_COLLECTION
    records,offset=run.index.scroll(name,limit=1000,with_payload=True,with_vectors=True)
    assert offset is None and records
    params=run.index.get_collection(name).config.params
    # Only fixture data is copied. Checkpoint a stopped embedded database, never
    # copy active SQLite files or touch the user's index.
    primary=run.TMP/"primary"
    with closing(QdrantClient(path=str(primary))) as db:
        db.create_collection(name,vectors_config=params.vectors,sparse_vectors_config=params.sparse_vectors)
        db.upsert(name,points=[models.PointStruct(id=r.id,payload=r.payload,vector=r.vector) for r in records])
    def fingerprint(db):
        items,_=db.scroll(name,limit=1000,with_payload=True,with_vectors=True)
        canonical=json.dumps([r.model_dump(mode="json") for r in items],sort_keys=True)
        return hashlib.sha256(canonical.encode()).hexdigest()
    backup=run.TMP/"backup"
    restore=run.TMP/"restored"
    with closing(QdrantClient(path=str(primary))) as db:
        checksum=fingerprint(db)
    shutil.copytree(primary,backup)
    then=time.monotonic()
    shutil.copytree(backup,restore)
    from app.services.retrieval import qdrant_service
    with closing(QdrantClient(path=str(restore))) as db:
        recovered=fingerprint(db)
        with patch.object(qdrant_service,"client",db):
            hits=run.search_enterprise_knowledge(run.CASES[0]["query"],limit=5)
        run.save("recovery",dict(count=len(records),before=checksum,after=recovered,
             seconds=time.monotonic()-then,expected=run.CASES[0]["gold"],hits=[d["source"] for d in hits]))
        assert recovered==checksum and hits[0]["source"] in run.CASES[0]["gold"]
