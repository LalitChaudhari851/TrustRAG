"""Compare patched Debian 13 slim OS layers against the reviewed runtime OS findings."""

import json
import subprocess
from collections import Counter
from pathlib import Path

BASE = "python:3.11-slim-trixie@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34"
SCANNER = "aquasec/trivy@sha256:bcc376de8d77cfe086a917230e818dc9f8528e3c852f7b1aff648949b6258d1c"
DB = "trustrag-v1-trivy:/root/.cache/trivy:ro"
here = Path(__file__).resolve().parent
scratch = here.parents[1] / "scratch"
scratch.mkdir(exist_ok=True)


def docker(*args):
    return subprocess.check_output(
        ["docker", *args], encoding="utf8", timeout=420
    ).strip()


def scan(image):
    with subprocess.Popen(["docker", "save", image], stdout=subprocess.PIPE) as export:
        args = [
            "docker",
            "run",
            "--rm",
            "-i",
            "--network",
            "none",
            "-v",
            DB,
            "--entrypoint",
            "/bin/sh",
            SCANNER,
            "-ec",
            "cat >/tmp/base.tar && trivy image --cache-backend memory --input /tmp/base.tar --skip-db-update "
            "--skip-java-db-update --offline-scan --scanners vuln --pkg-types os --no-progress --format json",
        ]
        data = json.loads(
            subprocess.check_output(args, stdin=export.stdout, timeout=600)
        )
        assert export.wait() == 0
    assert data["Metadata"]["DiffIDs"] == json.loads(
        docker("image", "inspect", "--format={{json .RootFS.Layers}}", image)
    )
    return next(g["Vulnerabilities"] for g in data["Results"] if g["Type"] == "debian")


def summarize(rows):
    return dict(
        rows=len(rows),
        ids=len({v["VulnerabilityID"] for v in rows}),
        severity=dict(Counter(v["Severity"] for v in rows)),
        fixes=sum(bool(v.get("FixedVersion")) for v in rows),
        critical=sorted(
            {v["VulnerabilityID"] for v in rows if v["Severity"] == "CRITICAL"}
        ),
        high_packages=dict(
            Counter(v["PkgName"] for v in rows if v["Severity"] == "HIGH")
        ),
    )


metadata = json.loads(
    docker(
        "run",
        "--rm",
        "--network",
        "none",
        "-v",
        DB,
        "--entrypoint",
        "cat",
        SCANNER,
        "/root/.cache/trivy/db/metadata.json",
    )
)
report = dict(base=BASE, scanner=SCANNER, database=metadata)
for component in ("ui", "api"):
    extra = (
        " && apt-get install -y --no-install-recommends libgomp1"
        if component == "api"
        else ""
    )
    recipe = f"FROM {BASE}\nRUN apt-get update && apt-get upgrade -y{extra} && rm -rf /var/lib/apt/lists/*\n"
    tag = f"trustrag-{component}:trixie-os-review"
    with (scratch / f"{component}-trixie-build.log").open("wb") as log:
        subprocess.run(
            ["docker", "build", "--progress=plain", "-t", tag, "-"],
            input=recipe.encode(),
            stdout=log,
            stderr=subprocess.STDOUT,
            timeout=600,
            check=True,
        )
    image = docker("image", "inspect", "--format={{.Id}}", tag)
    rows = scan(image)
    installed = docker(
        "run",
        "--network",
        "none",
        "--rm",
        image,
        "dpkg-query",
        "-W",
        "libsqlite3-0",
        "zlib1g",
    )
    original = json.loads((here / f"{component}-rootfs.json").read_text())
    previous = next(g["findings"] for g in original["groups"] if g["kind"] == "debian")
    result = dict(
        image=image,
        recipe=recipe,
        packages=installed.splitlines(),
        bookworm=summarize(previous),
        trixie=summarize(rows),
        findings=[
            {
                k: v.get(k)
                for k in (
                    "VulnerabilityID",
                    "PkgName",
                    "InstalledVersion",
                    "FixedVersion",
                    "Severity",
                    "Status",
                )
            }
            for v in rows
        ],
    )
    report[component] = result
    (here / "base-comparison.json").write_text(
        json.dumps(report, indent=2), encoding="utf8"
    )
    print(component, result["trixie"], flush=True)
