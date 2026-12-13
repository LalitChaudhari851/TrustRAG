"""Source review v2. Match by snapshot IDs, never by ranks."""
import json
from pathlib import Path
from index_review import passages

here=Path(__file__).resolve().parent
source=json.loads((here.parent/"data/retrieval_golden_seed_v1.json").read_text())
review={
19:[{"e5172a1a":"kubectl wait --for=condition=complete --timeout=300s job/job-wq-2"}],
20:[{"8fc6a306":"Resque"}],
21:[{"035b47c7":"number of Pods that must successfully complete"},{"81a4f786":"maximum concurrent Pods"}],
22:"The indexed examples show Forbid but do not establish all three allowed values.",
23:"The indexed example shows a number without the requested missed-start semantics.",
24:"No matching Apache Bench command in this snapshot.",
25:[{"31697516":"multiple valid options for updateMode"}],
26:[{"6d56e8c5":"place it on a matching resource","2a1753e2":"find a suitable node"}],
27:[{"deab0f6f":"Manages the network rules"}],
28:"No source for the requested Perl Pi computation in this snapshot.",
29:[{"27e1a8a2":"kubectl get events --sort-by=.metadata.creationTimestamp",
     "77dc5701":"kubectl get events --sort-by=.metadata.creationTimestamp"}],
30:[{"65050403":"databricks jobs create --json @<file-path>"}],
37:"Job concurrency is documented but interaction with recurring policy lacks complete evidence.",
38:"HPA target present, Apache Bench procedure unresolved.",
39:[{"3dd9d259":"minikube start --driver=docker"},{"d7ffbe9f":"minikube version"}],
40:[{"ae33514d":"forward facing REST interface"},{"a0679ae4":"persisting cluster state"}]}
rows=[]
for record in source["records"]:
    if record["split"]!="test":
        continue
    result=review.get(int(record["id"].split("_")[1]))
    row={"id":record["id"],"query":record["query"],"groups":[]}
    if isinstance(result,str):
        row.update(status="unresolved",reason=result)
    elif result:
        row["status"]="source_reviewed"
        for group in result:
            alternatives={}
            for prefix,span in group.items():
                key,=[k for k in passages if k.startswith(prefix)]
                assert span in " ".join(passages[key].split())
                alternatives[key]=span
            row["groups"].append(alternatives)
    else:
        row["status"]="inherited_negative"
    rows.append(row)
(here/"hard-v2.json").write_text(json.dumps(rows,indent=2))
