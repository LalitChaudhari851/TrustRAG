"""Block release on missing inventory, unresolved orjson risk or OSV matches.

Only sends normalized package names and versions to OSV. Inspects the immutable
local image ID without starting the API, mounting files or granting networking.
"""
import argparse
import json
import subprocess
import sys
import urllib.request


def inspect_image(ref):
    image = subprocess.check_output(
        ["docker", "image", "inspect", "--format={{.Id}}", ref], text=True
    ).strip()
    if not image.startswith("sha256:"):
        raise ValueError("Missing image digest")
    code = ("import importlib.metadata as m, json; "
            "print(json.dumps(sorted((d.name.lower(),d.version) for d in m.distributions())))")
    raw = subprocess.check_output(
        ["docker", "run", "--rm", "--network", "none", "--entrypoint", "python", image, "-c", code],
        text=True, timeout=90
    )
    return image, json.loads(raw)


def parse_deferred(items):
    """Parse exact package==version:ADVISORY_ID deferrals for non-release branches."""
    deferred = set()
    for item in items:
        if "==" not in item or ":" not in item:
            raise ValueError(f"Expected package==version:ADVISORY_ID, got {item!r}")
        pkg_ver, advisory = item.rsplit(":", 1)
        pkg, version = pkg_ver.split("==", 1)
        if not pkg or not version or not advisory:
            raise ValueError(f"Incomplete deferral entry: {item!r}")
        deferred.add((pkg.strip().lower(), version.strip(), advisory.strip()))
    return deferred


def check(packages, *, ui=False, deferred=()):
    required = "streamlit" if ui else "fastapi"
    if not packages or not any(name == required for name, _ in packages):
        raise ValueError("Incomplete UI inventory" if ui else "Incomplete API inventory")
    allowed = set(deferred)
    findings = []
    deferred_findings = []
    for offset in range(0, len(packages), 60):
        batch = packages[offset:offset + 60]
        payload = {"queries": [{"package": {"name": name, "ecosystem": "PyPI"}, "version": version}
                               for name, version in batch]}
        req = urllib.request.Request("https://api.osv.dev/v1/querybatch",
                                     json.dumps(payload).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as response:
            rows = json.load(response)["results"]
        for (name, version), row in zip(batch, rows, strict=True):
            if not isinstance(row, dict) or set(row) - {"vulns"}:
                raise ValueError("Unexpected advisory result")
            ids = [item["id"] for item in row.get("vulns", [])]
            orjson_risk = name == "orjson" and version in {"3.12.0", "3.13.0"}
            blocking = [aid for aid in ids if (name, version, aid) not in allowed]
            skipped = [aid for aid in ids if (name, version, aid) in allowed]
            if skipped:
                deferred_findings.append({"package": name, "version": version, "ids": skipped})
            if blocking or orjson_risk:
                findings.append({"package": name, "version": version, "ids": blocking})
    return findings, deferred_findings


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image")
    parser.add_argument("--ui", action="store_true", help="Require the Streamlit frontend inventory")
    parser.add_argument(
        "--defer",
        action="append",
        default=[],
        metavar="PKG==VER:ID",
        help="Non-release exact advisory deferral (still reported in output; never use on release tags)",
    )
    args = parser.parse_args()
    image, packages = inspect_image(args.image)
    findings, deferred_findings = check(packages, ui=args.ui, deferred=parse_deferred(args.defer))
    print(json.dumps(dict(
        image=image,
        checked=len(packages),
        findings=findings,
        deferred=deferred_findings,
    ), indent=2))
    sys.exit(1 if findings else 0)
