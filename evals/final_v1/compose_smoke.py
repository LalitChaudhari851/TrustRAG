"""Rehearse private Compose startup with isolated storage, no published ports or internet."""

import json
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[1]
sys.path.insert(0, str(root / "scripts"))
from prepare_private_demo import prepare

project = "trustragtest" + uuid.uuid4().hex
work = Path(tempfile.mkdtemp(dir=root / "scratch", prefix="compose-check-"))
fixture = root / "scratch/readiness-ir"
prepare(work / "deploy/private", "offline", uuid.uuid4().hex)
shutil.copyfile(root / "compose.yaml", work / "compose.yaml")
(work / "ui").mkdir()
compose = ["docker", "compose", "-p", project, "-f", "compose.yaml"]


def run(*cmd, timeout=600):
    return subprocess.check_output(
        [*compose, *cmd],
        cwd=work,
        encoding="utf-8",
        timeout=timeout,
        stderr=subprocess.PIPE,
    ).strip()


base = json.loads(run("config", "--format", "json"))
api = base["services"]["api"]
assert {str(p["published"]) for p in api["ports"]} == {"8080", "8501"}
assert all(p["host_ip"] == "127.0.0.1" for p in api["ports"])
assert not {"API_KEYS", "GROQ_API_KEY"} & base["services"]["ui"]["environment"].keys()
assert api["environment"]["DOCUMENT_ACCESS_MODE"] == "restricted"
snapshot = next((fixture / "bm25/models--Qdrant--bm25/snapshots").iterdir()).name
(work / "offline.yaml").write_text(f"""networks:
  default:
    internal: true
services:
  api:
    ports: !reset []
    restart: "no"
    volumes:
      - "{fixture.as_posix()}:/fixture:ro"
      - "{(fixture / "container-model").as_posix()}:/app/sentence-transformers/all-mpnet-base-v2:ro"
      - "./deploy/private/docs:/docs:ro"
    environment:
      DENSE_EMBEDDING_MODEL: /fixture/container-model
      HF_HUB_OFFLINE: "1"
      BM25_MODEL_PATH: /fixture/bm25/models--Qdrant--bm25/snapshots/{snapshot}
      FLASHRANK_CACHE_DIR: /fixture/ranker-cache
  ui:
    restart: "no"
""")
compose += ["-f", "offline.yaml"]
cfg = json.loads(run("config", "--format", "json"))
assert (
    not cfg["services"]["api"].get("ports") and cfg["networks"]["default"]["internal"]
)
assert cfg["volumes"]["state"]["name"] == project + "_state"
result = {
    "loopback_config": True,
    "api_secrets_separate": True,
    "internal_override": True,
}
try:
    run(
        "run",
        "--pull",
        "never",
        "--rm",
        "--no-deps",
        "api",
        "python",
        "-m",
        "app.ingestion.processor",
        "/docs",
        "demo",
    )
    result["cli_ingestion"] = True
    run("up", "-d", "--no-build", "--pull", "never", "--wait", "--wait-timeout", "450")
    result["both_healthy"] = True
    probe = "import requests; print(requests.get('http://127.0.0.1:8080/ready',timeout=5).status_code,requests.get('http://127.0.0.1:8080/config',timeout=5).status_code)"
    result["ui_to_api"] = run("exec", "-T", "ui", "python", "-c", probe)
    assert result["ui_to_api"] == "200 401"
except subprocess.CalledProcessError as exc:
    # Only local fixture data is used. Keep diagnostics outside Git.
    (work / "failure.log").write_text(
        (exc.output or "") + (exc.stderr or ""), encoding="utf8"
    )
    print("Inspect", work / "failure.log")
    raise
finally:
    (here / "compose-smoke.json").write_text(json.dumps(result, indent=2))
    print(result)
    run("down", "--volumes")
