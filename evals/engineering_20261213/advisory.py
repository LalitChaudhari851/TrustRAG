import json
from pathlib import Path
from urllib.request import urlopen

out=Path(__file__).resolve().parent
def get(url):
    with urlopen(url,timeout=20) as response:
        return json.load(response)

release=get("https://pypi.org/pypi/orjson/json")
data={"latest":release["info"]["version"],"records":[]}
for item in json.loads((out.parent/"post_migration_20261212/advisories.json").read_text())["advisories"]:
    d=get(item["source"])
    data["records"].append({k:d.get(k) for k in ["id","modified","withdrawn","severity"]} |
        {"matched":any("3.13.0" in a.get("versions",[]) for a in d["affected"])})
(out/"orjson.json").write_text(json.dumps(data,indent=2))
print(data)
