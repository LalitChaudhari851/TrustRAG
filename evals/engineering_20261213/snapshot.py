"""Verify frozen inputs, record final inputs and preserve the local pre-edit delta."""
from pathlib import Path
import hashlib
import difflib
import sys
from metrics import out, read, save

root=out.parents[1]
frozen=read("frozen.json")
original=root/"scratch"/"trustrag-dec13-original"

def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()

def verify():
    for rel, expected in frozen.items():
        path=(original if rel.startswith("app/") else root)/rel
        assert sha(path)==expected, rel

if __name__=="__main__":
    if "--restore" in sys.argv:
        # Reconstruct only into a new, isolated evaluation directory.
        original.mkdir(exist_ok=False)
        delta=read("baseline-delta.json")
        for rel in frozen:
            if not rel.startswith("app/"):
                continue
            dest=original/rel
            dest.parent.mkdir(parents=True,exist_ok=True)
            new=(root/rel).read_text(encoding="utf8").splitlines(keepends=True)
            for start,end,old in reversed(delta.get(rel, [])):
                new[start:end]=old
            dest.write_text("".join(new),encoding="utf8")
        verify()
    else:
        verify()
        delta={}
        for rel in frozen:
            if not rel.startswith("app/") or sha(root/rel)==frozen[rel]:
                continue
            a=(root/rel).read_text(encoding="utf8").splitlines(keepends=True)
            b=(original/rel).read_text(encoding="utf8").splitlines(keepends=True)
            ops=difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes()
            delta[rel]=[[i,j,b[m:n]] for op,i,j,m,n in ops if op!="equal"]
            for i,j,lines in reversed(delta[rel]):
                a[i:j]=lines
            assert a==b
        save("baseline-delta.json",delta)
        paths=[*(root/"app").rglob("*.py"),*out.glob("*.py"),*out.glob("*.md"),
               root/"Dockerfile",root/"requirements-prod.txt",root/"scripts/check_release_image.py",
               root/".github/workflows/validation.yml",out/"holdout.json",out/"development.json",
               out/"hard-v2.json",out.parent/"independent_20261206/protocol.md"]
        hashes={p.relative_to(root).as_posix():sha(p) for p in paths}
        save("final-hashes.json",hashes)
        if (out/"image-inventory.json").exists():
            sources=read("image-inventory.json")["sources"]
            assert {k:v for k,v in hashes.items() if k.startswith("app/")}==sources
            print("Verified",len(sources),"image source files")
