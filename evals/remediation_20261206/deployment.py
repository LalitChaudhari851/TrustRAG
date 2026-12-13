"""Isolated two-instance chat-store recovery drill using only loopback in a Docker network namespace."""
import json
import os
import subprocess
import time
from pathlib import Path
from uuid import uuid4

here = Path(__file__).resolve().parent
root = here.parents[1]
tag = "trustrag-validation-"+uuid4().hex[:10]
pg = tag+"-db"
image = tag+":local"
servers = [tag+"-a",tag+"-b"]
started = []
report = {"checks":{}, "image":image}
def docker(*args, timeout=150):
    result = subprocess.run(["docker",*args],capture_output=True,text=True,encoding="utf8",errors="replace",timeout=timeout)
    if args[0] == "build":
        (root/"scratch"/"remediation-image-build.log").write_text(result.stderr,encoding="utf8")
    if result.returncode:
        raise RuntimeError(result.stderr[-2500:] or "Docker command failed")
    return result.stdout.strip()
def wait(command, attempts=80):
    for _ in range(attempts):
        try: return command()
        except RuntimeError: time.sleep(1)
    return command()
def probe(port,path,restored=False):
    name = servers[1] if port==8082 else servers[0]
    script = ("import urllib.request,json; "
              f"req=urllib.request.Request('http://127.0.0.1:{port}{path}',headers={{'X-API-Key':'fixture'}}); "
              "print(json.load(urllib.request.urlopen(req,timeout=3)))")
    return docker("exec",name,"python","-c",script)
try:
    docker("build","-t",image,".",timeout=1800)
    report["checks"]["production_dockerfile_built"] = True
    docker("run","-d","--rm","--name",pg,"--network","none","--tmpfs","/var/lib/postgresql/data",
           "-e","POSTGRES_HOST_AUTH_METHOD=trust","postgres:16-alpine")
    started.append(pg)
    wait(lambda:docker("exec",pg,"pg_isready","-U","postgres"))
    docker("exec",pg,"createdb","-U","postgres","chat")
    for i,name in enumerate(servers):
        port=8081+i
        cmd=("import shutil,os; shutil.copytree('/fixture/index','/tmp/test-index'); "
             f"os.execvp('uvicorn',['uvicorn','app.main:app','--host','127.0.0.1','--port','{port}'])")
        env={"QDRANT_CLUSTER_ENDPOINT":"/tmp/test-index","EMBEDDING_BACKEND":"local",
             "DENSE_EMBEDDING_MODEL":"/fixture/container-model","QDRANT_COLLECTION":"enterprise_rag_v2",
             "CHAT_DATABASE_URL":"postgresql://postgres@127.0.0.1/chat","AUTH_MODE":"apikey","API_KEYS":"fixture",
             "GROQ_API_KEY":"placeholder","HF_HUB_OFFLINE":"1",
             "LOGFIRE_SEND_TO_LOGFIRE":"false","SQLITE_DB_PATH":"/tmp/checkpoints.db"}
        flags=[val for k,v in env.items() for val in ("-e",k+"="+v)]
        docker("run","-d","--rm","--name",name,"--network","container:"+pg,
               "--mount",f"type=bind,source={root/'scratch/readiness-ir'},target=/fixture,readonly",
               *flags,image,"python","-c",cmd)
        started.append(name)
        wait(lambda:probe(port,"/ready"))
    report["checks"]["two_api_readiness"] = True
    report["uid"] = docker("exec",servers[0],"id","-u")
    owner = "apikey-"+__import__("hashlib").sha256(b"fixture").hexdigest()[:12]
    seed=("from app.models.feedback_db import add_thread_message; "
          f"q=add_thread_message('restore-check','{owner}','user','fixture',pending=True); "
          f"add_thread_message('restore-check','{owner}','assistant','recovery marker',reply_to=q)")
    docker("exec",servers[0],"python","-c",seed)
    # Both instances must expose the same owner-scoped durable record.
    for port in (8081,8082):
        assert "recovery marker" in probe(port,"/v1/threads/restore-check")
    report["checks"]["cross_replica_history"]=True
    docker("stop",servers[0])
    started.remove(servers[0])
    assert "recovery marker" in probe(8082,"/v1/threads/restore-check")
    report["checks"]["surviving_api_reads_history"]=True
    docker("exec",pg,"pg_dump","-U","postgres","-Fc","-f","/tmp/backup.dump","chat")
    docker("exec",pg,"createdb","-U","postgres","restored")
    docker("exec",pg,"pg_restore","-U","postgres","-d","restored","/tmp/backup.dump")
    data=docker("exec","-e","CHAT_DATABASE_URL=postgresql://postgres@127.0.0.1/restored",servers[1],
                "python","-c",f"from app.models.feedback_db import get_thread_detail; print(get_thread_detail('restore-check','{owner}'))")
    assert "recovery marker" in data and "completed" in data
    report["checks"]["pg_dump_restored_with_turn_state"]=True
except Exception as exc:
    report["error"]=str(exc)[:1500]
    raise
finally:
    for name in reversed(started):
        subprocess.run(["docker","stop",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    (Path(os.getenv("TRUSTRAG_RESULTS_DIR", here))/"deployment.json").write_text(json.dumps(report,indent=2),encoding="utf8")
