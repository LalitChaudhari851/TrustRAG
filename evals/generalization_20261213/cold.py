"""Concurrent cold-start control. Actual initialization functions, fake slow model constructors."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from types import ModuleType
import subprocess,sys,time,json,os
from unittest.mock import patch
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]))
os.environ.update(EMBEDDING_BACKEND="local",LOGFIRE_SEND_TO_LOGFIRE="false",LANGSMITH_TRACING="false",HF_HUB_OFFLINE="1")
from app.services.retrieval import embedding,ranking_service
def run(mod,method,attr):
    ready=Barrier(8)
    def load(*a,**kw):
        time.sleep(.08)
        return object()
    def start(_):
        ready.wait()
        getattr(mod,method)()
    with patch.object(mod,attr,side_effect=load) as construct:
        with ThreadPoolExecutor(8) as threads:
            list(threads.map(start,range(8)))
        return construct.call_count
results={}
for m,f,a in [(embedding,"_init","_load_fallback"),(ranking_service,"_get_ranker","Ranker")]:
    src=Path(m.__file__).relative_to(here.parents[1]).as_posix()
    old=ModuleType("original")
    exec(subprocess.check_output(["git","show","8b47719:"+src]),old.__dict__)
    results[f]=[run(mod,f,a) for mod in [old,m]]
print(results)
(here/"cold.json").write_text(json.dumps(results,indent=2))
