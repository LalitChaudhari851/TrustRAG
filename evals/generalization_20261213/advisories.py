from pathlib import Path
import json,urllib.request,importlib.metadata as metadata
here=Path(__file__).resolve().parent
def get(url):
    with urllib.request.urlopen(url,timeout=30) as response:return json.load(response)
version=get("https://pypi.org/pypi/orjson/json")["info"]["version"]
report={"latest":version,"local":metadata.version("orjson"),"records":[],"requires":{}}
for n in range(4403,4407):
    obj=get(f"https://api.osv.dev/v1/vulns/PYSEC-2026-{n}")
    listed=[v for a in obj["affected"] for v in a.get("versions",[])]
    report["records"].append(dict(id=obj["id"],withdrawn=obj.get("withdrawn"),modified=obj.get("modified"),
        summary=obj["summary"],ranges=[a.get("ranges") for a in obj["affected"]],latest_listed=version in listed))
for name in ("langchain-core","langsmith","langgraph","langgraph-sdk","langgraph-checkpoint-postgres","litellm"):
    report["requires"][name]=[v for v in metadata.requires(name) or [] if "orjson" in v.lower() or "langsmith" in v.lower()]
(here/"advisories.json").write_text(json.dumps(report,indent=2))
print(version,[(a["id"],a["latest_listed"]) for a in report["records"]])
