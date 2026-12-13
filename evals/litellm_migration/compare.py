"""Align historical gateway observations by endpoint and frozen fixture ID."""
import hashlib
import json
from pathlib import Path
from statistics import mean, median

out = Path(__file__).resolve().parent
root = out.parents[1]
before = out.parent / "remediation_20261206"
older = out.parent / "independent_20261206"


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def summarize(rows, stream, current):
    completed = []
    for row in rows:
        payload = row if current or not stream else row["done"]
        model = payload.get("model_used") or payload.get("model")
        if row.get("answer") and model:
            completed.append((row, payload))
    tokens = [p["usage"]["total_tokens"] for _, p in completed if p.get("usage")]
    gen = [r.get("request_or_stream_open_ms", r.get("generation_ms")) for r, _ in completed]
    ttft = [p["time_to_first_token_ms"] for _, p in completed if p.get("time_to_first_token_ms") is not None]
    return {"requests": len(rows), "generated": len(completed),
            "median_completed_e2e_ms": median([r["ms"] for r, _ in completed]) if completed else None,
            "median_completed_generation_ms": median(gen) if gen and not stream else None,
            "median_server_ttft_ms": median(ttft) if ttft else None,
            "mean_reported_generation_tokens": mean(tokens) if tokens else None}


live = load(out/"live.json")["routes"]
report = {}
for route, filename in [("/query","live.json"), ("/v1/chat/stream","live-stream.json")]:
    stream = route.endswith("stream")
    group = [r for r in live if r["route"] == route]
    ids = [r["id"] for r in group]
    row = {"ids": ids, "litellm": summarize(group, stream, True)}
    for name, folder in [("older_working_portkey", older), ("portkey_auth_failure", before/"repeat")]:
        by_id = {r["id"]: r for r in load(folder/filename)}
        row[name] = summarize([by_id[i] for i in ids], stream, False)
    report[route] = row

image = out/"image"
if (image/"image-ranking.json").exists():
    old = load(before/"image-ranking.json")
    new = load(image/"image-ranking.json")
    report["retrieval"] = {"queries": len(new), "identical_rows": new == old,
                           "old_mean_recall": mean(r["recall"] for r in old if r["recall"] is not None),
                           "new_mean_recall": mean(r["recall"] for r in new if r["recall"] is not None)}
    inventory = load(image/"image-inventory.json")
    report["image_source_mismatches"] = [name for name, h in inventory["sources"].items()
        if hashlib.sha256((root/name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() != h]
(out/"comparison.json").write_text(json.dumps(report, indent=2), encoding="utf8")
