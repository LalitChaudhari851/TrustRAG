"""Reuse the frozen audit harness and redirect every output to a new location."""
import argparse
import json
import runpy
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
original = here.parent / "independent_20261206"
sys.path.insert(0, str(original))
import run

parser = argparse.ArgumentParser()
parser.add_argument("mode", choices=["offline","live","load","policy","stream","seed","noise"])
parser.add_argument("--heldout", action="store_true")
args = parser.parse_args()
destination = here / ("heldout" if args.heldout else "repeat")
destination.mkdir(exist_ok=True)
run.HERE = destination
fixture = here/"heldout.json" if args.heldout else original/"fixture.json"
run.FIX = json.loads(fixture.read_text())
run.CASES = run.FIX["cases"]
(destination/"fixture.json").write_bytes(fixture.read_bytes())
if args.mode in {"seed","noise","stream"}:
    script = {"seed":"seed_diagnosis.py","noise":"noise.py","stream":"stream_sample.py"}[args.mode]
    runpy.run_path(str(original/script),run_name="__main__")
elif args.mode in {"load","policy"}:
    sys.argv = ["extended.py",args.mode]
    runpy.run_path(str(original/"extended.py"),run_name="__main__")
else:
    with run.patch.object(run.main,"check_models_availability",return_value={"warnings":[]}), run.TestClient(run.main.app) as api:
        info = run.build()
        if args.mode=="offline":
            run.offline(api,info)
        else:
            run.live(api,info)
