"""Stream local images into offline Trivy. Raw output stays in ignored scratch."""

import collections
import json
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
scratch = here.parents[1] / "scratch"
for target in sys.argv[1:] or ["api", "ui"]:
    assert target in {"api", "ui"}
    tag = "trustrag-" + target + ":v1-review"
    image = subprocess.check_output(
        ["docker", "image", "inspect", "--format={{.Id}}", tag], text=True
    ).strip()
    raw = scratch / ("v1-" + target + "-trivy.json")
    with (
        subprocess.Popen(["docker", "save", image], stdout=subprocess.PIPE) as save,
        raw.open("wb") as output,
    ):
        scan = subprocess.run(
            [
                "docker",
                "run",
                "-i",
                "--rm",
                "--network",
                "none",
                "--mount",
                "type=volume,src=trustrag-v1-trivy,dst=/root/.cache/trivy",
                "--entrypoint",
                "/bin/sh",
                "aquasec/trivy:0.69.3",
                "-ec",
                "cat >/tmp/local.tar && trivy image --input /tmp/local.tar --skip-db-update "
                "--skip-java-db-update --offline-scan --scanners vuln --no-progress --timeout 15m --format json",
            ],
            stdin=save.stdout,
            stdout=output,
            timeout=1800,
        )
        save.stdout.close()
        scan.check_returncode()
        assert save.wait() == 0
    data = json.loads(raw.read_bytes())
    # Docker Desktop's image index ID and the config hash reported by Trivy differ.
    layers = subprocess.check_output(
        ["docker", "image", "inspect", "--format={{json .RootFS.Layers}}", image]
    )
    assert json.loads(layers) == data["Metadata"]["DiffIDs"]
    groups = []
    for group in data["Results"]:
        findings = group.get("Vulnerabilities", [])
        groups.append(
            dict(
                kind=group["Type"],
                counts=dict(collections.Counter(v["Severity"] for v in findings)),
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
                    for v in findings
                ],
            )
        )
    assert groups
    (here / (target + "-trivy.json")).write_text(
        json.dumps(
            dict(
                image=image,
                scanner="0.69.3",
                os=data["Metadata"]["OS"],
                created=data.get("CreatedAt"),
                groups=groups,
            ),
            indent=2,
        )
    )
    print(target, [(g["kind"], g["counts"]) for g in groups], flush=True)
