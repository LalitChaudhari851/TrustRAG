"""Alternate stress setup after two Windows manifest failures. Same application and records.
Only change the scratch location for the test manifest. Retry the entire public ingestion
operation up to twice on a transient Windows sharing error before measuring requests.
"""
from pathlib import Path
import sys
here=Path(__file__).resolve().parent
script=here/"study.py"
source=script.read_text(encoding="utf8")
sys.argv=[str(script),"stress","meridian"]
setup="""
from app.ingestion import processor
from tempfile import mkdtemp
processor.MANIFEST_FILE=str(Path(mkdtemp(prefix="trustrag-study-"))/"ingestion_manifest.json")
ingest=processor.process_directory
def retry_directory(*a,**kw):
    for attempt in range(3):
        try:
            value=ingest(*a,**kw)
            run.save("setup",dict(attempts=attempt+1,manifest_records=len(processor.load_manifest())))
            return value
        except PermissionError as exc:
            if getattr(exc,"winerror",None) not in (5,32) or attempt==2: raise
            time.sleep(2)
processor.process_directory=retry_directory
"""
assert source.count("base=run.TMP")==1
source=source.replace("base=run.TMP",setup+"\nbase=run.TMP")
source=source.replace('assert not info["missing_sources"]','''assert not info["missing_sources"]
        prior=json.loads((here/"candidate/meridian/retrieval.json").read_text(encoding="utf8"))
        assert info["indexed"]==prior["inputs"]["indexed"]''')
exec(compile(source,str(script),"exec"))
