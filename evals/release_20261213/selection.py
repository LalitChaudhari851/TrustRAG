"""Controlled development on constructed independent ranking errors."""
import sys,json,subprocess,types
from pathlib import Path
out=Path(__file__).resolve().parent
sys.path.insert(0,str(out.parents[1]))
from app.services.retrieval.coverage import complement
before=types.ModuleType("before")
exec(subprocess.check_output(["git","show","2ff424c:app/services/retrieval/coverage.py"]),before.__dict__)
cases=[
 ("Which project owns the cache and what is its purge interval?", "Vega project owns the cache.", "The cache purge interval is 19 minutes.",True,True),
 ("Compare syncLimit and batchLimit on Orion.","Orion syncLimit is 6.","Orion batchLimit is 2.",True,True),
 ("Which group maintains the red portal?","The red portal forwards notices to Golden Orchard.","Golden Orchard is maintained by Drift.",False,True),
 ("What does the current payroll export schedule require?","Retired payroll export schedule requires nightly approval.","Approved current payroll export schedule requires approval twice daily.",False,True),
 ("Which log format applies to the latest Summit collector?","Summit collector log format is discussed elsewhere.","Active Summit collector revision D uses JSON log format.",True,True),
 ("How many active folders does Delta support?","Delta supports 19 active folders.","Delta support policy explains how many staff answer calls.",False,False),
 ("Which service handles the Atlas alert?","The Atlas alert is handled by Spring.","A service bulletin for Atlas clients.",False,False),
 ("What is the current Green scheduler quota?","Current Green scheduler quota is 10.","Retired Green scheduler quota is 5.",False,False),
 ("Who owns the Orion service?","Orion service is owned by Gale.","Orion service uses queues.",False,False),
 ("How long does an export to Pacific take?","An export to Pacific takes two days.","Pacific export format is JSON.",False,False)]
rows=[]
for q,first,second,same,need in cases:
    primary=dict(source="runbook",id="p",content=first)
    other=dict(source="runbook" if same else "directory",id="s",content=second)
    rows.append(dict(q=q,primary=first,other=second,same_source=same,needed=need,
                     baseline=bool(before.complement(q,[primary,other],[primary])),
                     candidate=bool(complement(q,[primary,other],[primary]))))
for arm in ("baseline","candidate"):
    print(arm,sum(r[arm]==r["needed"] for r in rows),[r["q"] for r in rows if r[arm]!=r["needed"]])
(out/"development.json").write_text(json.dumps(rows,indent=2))
