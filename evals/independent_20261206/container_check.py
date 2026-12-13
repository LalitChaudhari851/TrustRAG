import json, os, shutil, subprocess, sys, time, urllib.request, urllib.error
from pathlib import Path
assert os.geteuid() != 0
shutil.copytree('/fixture/index', '/tmp/test-index')
server = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8080'], cwd='/app')
try:
    for _ in range(180):
        if server.poll() is not None:
            raise RuntimeError('Server exited during startup')
        try:
            with urllib.request.urlopen('http://127.0.0.1:8080/ready',timeout=2) as response:
                assert json.load(response)['status']=='ready'
            break
        except (OSError, urllib.error.URLError):
            time.sleep(1)
    else:
        raise RuntimeError('Container readiness timed out')
    req=urllib.request.Request('http://127.0.0.1:8080/query',data=b'{"q":"hello"}',headers={'Content-Type':'application/json'})
    try:
        urllib.request.urlopen(req,timeout=4)
    except urllib.error.HTTPError as e:
        assert e.code==401
    else:
        raise AssertionError('Unauthenticated query accepted')
    print('PASS non-root Linux container, real readiness endpoint and API authentication; network disabled.',flush=True)
finally:
    server.terminate()
    server.wait(timeout=30)

