"""Check that reported outcomes correspond to the measured artifacts."""
from metrics import read, save, out
import hashlib
from xml.etree import ElementTree

suite=ElementTree.parse(out/"final-suite.xml").getroot().find("testsuite")
seed={r["id"]:r for r in read("seed.json")}
image=read("image-ranking.json")
assert len(seed)==50 and len(image)==20
audit=dict(tests={k:int(suite.attrib[k]) for k in ("tests","errors","failures","skipped")},
           image_rank_disagreement=[r["id"] for r in image if seed[r["id"]]["rank"][0]["selected"]!=r["returned"]],
           after_supplement=[r["id"] for r in image if seed[r["id"]]["final"]!=r["returned"]],
           changed_since_first_replay=[r["id"] for r in read("optimized/seed.json") if r["final"]!=seed[r["id"]]["final"]])
sources=read("image-inventory.json")["sources"]
assert {k:v for k,v in read("final-hashes.json").items() if k.startswith("app/")}==sources
assert read("image-advisories.json")["matches"]["orjson"]["ids"]==read("release-gate.json")["findings"][0]["ids"]
for k,v in read("frozen.json").items():
    if k.startswith("evals/"):
        assert hashlib.sha256((out.parents[1]/k).read_bytes().replace(b"\r\n",b"\n")).hexdigest()==v
for group in ("alder","nacre","peregrine","holdout"):
    path="final/"+group+"/"
    review=[r for rows in read("review.json").values() for r in rows if r["group"]==group]
    for r,x in zip(read(path+"live.json"),review,strict=True):
        assert r["id"]==x["id"] and r["route"]==x["route"]
        assert hashlib.sha256(r["answer"].encode()).hexdigest()==x["response_sha256"]
    assert read(path+"fixture.json")==read(("holdout.json" if group=="holdout" else
                                             "../post_migration_20261212/"+group+"/fixture.json"))
print(audit)
save("verification.json",audit)
