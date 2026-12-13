"""Run the validation cohorts sequentially with fresh local state and separate logs."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
root = here.parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("group", choices=["tests","offline","providers"])
args = parser.parse_args()
scratch = Path(tempfile.mkdtemp(prefix="validation-", dir=root/"scratch"))
os.environ.update(TMP=str(scratch),TEMP=str(scratch),TMPDIR=str(scratch),
                  QDRANT_CLUSTER_ENDPOINT=":memory:", HF_HUB_OFFLINE="1", EMBEDDING_BACKEND="local",
                  LOGFIRE_SEND_TO_LOGFIRE="false", LANGSMITH_TRACING="false", LOGFIRE_TOKEN="",
                  CHAT_DATABASE_URL="", DATABASE_URL="", DOCUMENT_ACCESS_MODE="shared",DOCUMENT_POLICY_FILE="",
                  SQLITE_DB_PATH=str(scratch/"graph.db"), FEEDBACK_DB_PATH=str(scratch/"chat.db"))
if args.group=="tests":
    commands=[["-m","pytest","-q","tests",f"--junitxml={Path(os.getenv('TRUSTRAG_RESULTS_DIR', here))/'final-suite.xml'}",f"--basetemp={scratch/'pytest'}"]]
elif args.group=="offline":
    commands=[[str(here/"evaluate.py"),"offline","--heldout"],[str(here/"evaluate.py"),"load"],
              [str(here/"experiment.py"),"--split","test"],[str(here/"evaluate.py"),"noise"]]
else:
    commands=[[str(here/"evaluate.py"),"live"],[str(here/"evaluate.py"),"stream"],
              [str(here/"evaluate.py"),"policy"],[str(here/"evaluate.py"),"live","--heldout"]]
print(scratch,flush=True)
status=0
for i,cmd in enumerate(commands):
    log=scratch/f"{args.group}-{i}.log"
    with log.open("w",encoding="utf8") as output:
        rc=subprocess.run([sys.executable,*cmd],cwd=root,stdout=output,stderr=subprocess.STDOUT).returncode
    print(i,rc,log,flush=True)
    status=max(status,int(rc!=0))
sys.exit(status)
