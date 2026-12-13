"""Snapshot audited inputs, verify container sources, and export test outcomes without captured logs."""
import ast
import hashlib
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1]
fixture=json.loads((here/"fixture.json").read_text())
image=json.loads((here/"image-inventory.json").read_text(encoding="utf-8-sig"))
def sha(data):
    return hashlib.sha256(data.replace(b"\r\n",b"\n")).hexdigest()
mods={}
for folder in ("app","ui","evals","scripts","tests"):
    for p in (root/folder).rglob("*.py"):
        if here in p.parents: continue
        source=p.read_text(encoding="utf-8-sig")
        try: tree=ast.parse(source)
        except SyntaxError: continue
        mods[p.relative_to(root).as_posix()]={"lines":len(source.splitlines()),
            "functions":sum(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) for n in ast.walk(tree)),
            "sha256":sha(p.read_bytes())}
tracked=subprocess.check_output(["git","ls-files","app"],cwd=root,text=True).splitlines()
expected={p:sha(subprocess.check_output(["git","show","HEAD:"+p],cwd=root)) for p in tracked if p.endswith(".py")}
normalize=lambda s:" ".join(re.findall(r"\w+",s.lower()))
existing=set()
def questions(obj):
    if isinstance(obj,dict):
        for k,v in obj.items():
            if k in ("q","query","question","prompt") and isinstance(v,str):existing.add(normalize(v))
            else:questions(v)
    elif isinstance(obj,list):
        for v in obj:questions(v)
for p in list((root/"evals/data").glob("*.json"))+list((root/"evals").glob("*golden*.json")):
    questions(json.loads(p.read_text(encoding="utf-8-sig")))
suite=ET.parse(here/"test-results.xml").getroot()
cases=[{"test":r.get("classname")+"."+r.get("name"),"seconds":float(r.get("time","0")),
        "outcome":next((label for label in ("failure","error","skipped") if r.find(label) is not None),"passed")} for r in suite.iter("testcase")]
result={"commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip(),"modules":mods,
    "container_missing_or_different":sorted(p for p,h in expected.items() if image["sources"].get(p)!=h),
    "container_extra_modules":sorted(set(image["sources"])-set(expected)),"container_uid":image["uid"],
    "existing_unique_questions_checked":len(existing),"exact_normalized_question_overlaps":[c["id"] for c in fixture["cases"] if normalize(c["query"]) in existing],
    "tests":cases,"protocol_sha256":sha((here/"protocol.md").read_bytes()),"fixture_sha256_bytes":hashlib.sha256((here/"fixture.json").read_bytes()).hexdigest()}
(here/"inspection.json").write_text(json.dumps(result,indent=2),encoding="utf8")

