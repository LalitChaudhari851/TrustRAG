"""Offline paired background-interference test using the committed test split and a read-only snapshot copy."""
import hashlib
import json
import shutil
import sqlite3
import uuid
from run import *
from qdrant_client import QdrantClient, models
from app.services.retrieval.embedding import embed_texts,embed_sparse_texts
from evals.retrieval_dataset_schema import load_dataset

src=CACHE/"index";clone=TMP/"index-copy"
for p in src.rglob("storage.sqlite"):
    dest=clone/p.relative_to(src);dest.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(p.as_uri()+"?mode=ro",uri=True) as a,sqlite3.connect(dest) as b:a.backup(b)
shutil.copyfile(src/"meta.json",clone/"meta.json")
ref=QdrantClient(path=str(clone))
records=[r for r in load_dataset(str(ROOT/"evals/data/retrieval_golden_seed_v1.json")) if r.split=="test"]
processor.ensure_collection_exists(index,settings.QDRANT_COLLECTION)
pts,_=ref.scroll("enterprise_rag_v2",limit=1000,with_vectors=True,with_payload=True)
index.upsert(settings.QDRANT_COLLECTION,[models.PointStruct(id=p.id,vector=p.vector,payload=p.payload) for p in pts])
ref.close()
reports={}
def run(label):
    rows=[]
    for r in records:
        pool=search_enterprise_knowledge(r.query,limit=15,hybrid=True)
        selected=rerank_documents(r.query,pool)
        ids=[str(d["id"]) for d in selected]; gold=set(r.candidate_chunk_ids)
        rows.append({"id":r.id,"gold_count":len(gold),"ids":ids,"background_count":sum(d["source_type"]=="audit-background" for d in selected),
             "recall":len(set(ids)&gold)/len(gold) if gold else None,"candidate_hits":len(set(str(d["id"]) for d in pool)&gold)})
    reports[label]=rows
run("reference")
materials=[]
for p in sorted((ROOT/"processed_data/noisy").glob("*.json")):
    doc=json.loads(p.read_text(encoding="utf8"))
    choices=[c for c in doc.get("chunks",[]) if c.get("text","").strip()]
    if choices:
        for j in sorted({0,len(choices)//2}):
            text=choices[j]["text"]
            materials.append((hashlib.sha256((p.name+str(j)+text).encode()).hexdigest(),text,choices[j].get("section","")))
for start in range(0,len(materials),12):
    batch=materials[start:start+12];texts=[x[1] for x in batch]
    dense=embed_texts(texts);sparse=embed_sparse_texts(texts)
    index.upsert(settings.QDRANT_COLLECTION,[models.PointStruct(id=str(uuid.uuid5(uuid.NAMESPACE_URL,h)),vector={"dense":v,"sparse":w},
        payload={"source":"background-"+h[:8],"section":section,"text":t,"source_type":"audit-background"}) for (h,t,section),v,w in zip(batch,dense,sparse,strict=True)])
run("augmented")
save("noise",{"reference_points":len(pts),"added_points":len(materials),"background_chunk_digests":[h for h,_,_ in materials],"cohorts":reports})

