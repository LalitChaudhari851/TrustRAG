"""Use the archived API observer and isolate working state per collection."""
import json
import os
import sys
import shutil
import time
from pathlib import Path

here=Path(__file__).resolve().parent
root=here.parents[1]
arm=sys.argv[1]
assert arm in {"baseline","optimized","final"}
if arm=="baseline":
    sys.path.insert(0,str(root/"scratch/trustrag-dec13-original"))
    import app
source=here.parent/"post_migration_20261212/measure.py"
# Reuse only the original observer definitions, without its CLI entry point.
code=source.read_text(encoding="utf8")
definitions=code[:code.index("parser = argparse")] + code[code.index("current = ContextVar"):code.index("with run.TestClient(observed_app)")]
from types import SimpleNamespace
exec(compile(definitions,str(source),"exec"))
base=run.TMP
with run.TestClient(observed_app) as api:
    for name in sys.argv[2:]:
        args=SimpleNamespace(cohort=name)
        run.TMP=base/name
        run.TMP.mkdir()
        run.HERE=here/arm/name
        run.HERE.mkdir(parents=True,exist_ok=True)
        fixture=here/"holdout.json" if name=="holdout" else source.parent/name/"fixture.json"
        shutil.copyfile(fixture,run.HERE/"fixture.json")
        run.FIX=json.loads(fixture.read_text())
        run.CASES=run.FIX["cases"]
        cases={c["id"]:c for c in run.CASES}
        run.settings.QDRANT_COLLECTION=name
        info=run.build()
        assert not info["missing_sources"]
        live(api)
        # Separate loopback clients for offline controls and the policy-only sample.
        with run.TestClient(observed_app,client=("127.0.0."+str(sys.argv.index(name)),50000)) as local:
            run.offline(local,info)
        if arm in {"optimized","final"} and name=="alder":
            with run.TestClient(observed_app,client=("127.0.0.22",50000)) as controls:
                extended.policy(controls)
                extended.load_test(controls)
