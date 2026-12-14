"""Scan the installed filesystem of each local candidate without exporting image layers."""

import json
import subprocess
import uuid
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
scratch = here.parents[1] / "scratch"
volume = "trustragscan" + uuid.uuid4().hex
scanner = "aquasec/trivy:0.69.3"


def docker(*args):
    return subprocess.check_output(
        ["docker", *args], encoding="utf-8", timeout=750
    ).strip()


docker("volume", "create", volume)
try:
    docker(
        "run",
        "--rm",
        "--network",
        "none",
        "-v",
        volume + ":/tools",
        "--entrypoint",
        "/bin/sh",
        scanner,
        "-ec",
        'cp "$(command -v trivy)" /tools/trivy',
    )
    for target in ("ui", "api"):
        image = json.loads((here / (target + "-inventory.json")).read_text())["digest"]
        data = docker(
            "run",
            "--rm",
            "--network",
            "none",
            "--read-only",
            "--user",
            "0",
            "--security-opt",
            "no-new-privileges",
            "--tmpfs",
            "/tmp",
            "-v",
            volume + ":/tools:ro",
            "-v",
            "trustrag-v1-trivy:/vulndb:ro",
            "--entrypoint",
            "/tools/trivy",
            image,
            "rootfs",
            "--cache-dir",
            "/vulndb",
            "--skip-db-update",
            "--skip-java-db-update",
            "--offline-scan",
            "--scanners",
            "vuln",
            "--no-progress",
            "--timeout",
            "10m",
            "--skip-dirs",
            "/tools",
            "--skip-dirs",
            "/vulndb",
            "--format",
            "json",
            "/",
        )
        (scratch / ("v1-" + target + "-rootfs.json")).write_text(data, encoding="utf-8")
        scan = json.loads(data)
        groups = []
        for group in scan["Results"]:
            rows = group.get("Vulnerabilities", [])
            groups.append(
                dict(
                    kind=group["Type"],
                    counts=dict(Counter(r["Severity"] for r in rows)),
                    findings=[
                        {
                            k: r.get(k)
                            for k in (
                                "VulnerabilityID",
                                "PkgName",
                                "InstalledVersion",
                                "FixedVersion",
                                "Severity",
                                "Status",
                            )
                        }
                        for r in rows
                    ],
                )
            )
        assert any(g["kind"] == "debian" for g in groups)
        (here / (target + "-rootfs.json")).write_text(
            json.dumps(
                dict(
                    image=image,
                    scanner=scanner,
                    os=scan["Metadata"]["OS"],
                    created=scan.get("CreatedAt"),
                    groups=groups,
                ),
                indent=2,
            )
        )
        print(target, [(g["kind"], g["counts"]) for g in groups], flush=True)
finally:
    docker("volume", "rm", volume)
