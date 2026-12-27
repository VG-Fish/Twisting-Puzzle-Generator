import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import json, subprocess, sys, threading, time, urllib.request, urllib.error, io, zipfile, signal, os, glob

S = sys.argv[1]
local = len(sys.argv) < 3
base = "http://127.0.0.1:7871" if local else sys.argv[2]
TOK = os.environ.get("SPACE_TOKEN")
fails = []


class Session:
    def __init__(s):
        s.cookie = None

    def ask(s, path, body=None, method=None, ctype="application/json", want=200, quiet=False):
        data = body if isinstance(body, bytes) else None if body is None else json.dumps(body).encode()
        h = {"Content-Type": ctype}
        if s.cookie:
            h["Cookie"] = s.cookie
        if TOK:
            h["Authorization"] = "Bearer " + TOK
        t = time.time()
        try:
            with urllib.request.urlopen(
                urllib.request.Request(base + path, data=data, headers=h, method=method), timeout=300
            ) as r:
                for c in r.headers.get_all("Set-Cookie") or []:
                    if c.startswith("twisting"):
                        s.cookie = c.split(";")[0]
                        s.full = c
                out, code = r.read(), r.status
        except urllib.error.HTTPError as e:
            out, code = e.read(), e.code
        ok = code == want or want is None
        if not ok:
            fails.append((path, code, out[:200]))
        if not quiet:
            print(
                f"{'ok ' if ok else 'BAD'} {code} {time.time() - t:6.1f}s {len(out):>9} {path} {out[:120] if code >= 400 else ''}",
                flush=True,
            )
        return code, out


if local:
    log = open(S + "/gradio.log", "w")
    env = dict(
        os.environ,
        GRADIO_SERVER_PORT="7871",
        GRADIO_ANALYTICS_ENABLED="False",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONUNBUFFERED="1",
    )
    t0 = time.time()
    p = subprocess.Popen([S + "/z/venv/bin/python", "app.py"], cwd=S + "/z/stage", stdout=log, stderr=log, env=env)
try:
    for _ in range(200):
        try:
            urllib.request.urlopen(base + "/")
            break
        except urllib.error.HTTPError:
            break
        except OSError:
            time.sleep(0.2)
    if local:
        print(f"up after {time.time() - t0:.1f}s")
    a, b = Session(), Session()
    ex = {"a": {"source": "example-a"}, "b": {"source": "example-b"}}
    assert b"Twisting" in a.ask("/")[1]
    a.ask("/play/")
    a.ask("/api/release")
    print("   cookie:", a.full.split(";", 1)[1])
    rev = json.loads(a.ask("/api/release/create", ex)[1])["revision"]
    early = {}

    def slow():
        early["r"] = a.ask("/api/jigsaw/1.glb?clearance=true", want=None)

    th = threading.Thread(target=slow)
    th.start()
    time.sleep(1)
    print("-- B works while A waits for the clearance model")
    assert json.loads(b.ask("/api/release")[1])["project"] is None
    b.ask("/api/model", {}, want=404)
    b.ask(f"/api/candidates/1/a.png?r={rev}", want=404)
    b.ask("/api/release/create", ex)
    b.ask("/api/model", {})
    b.ask("/api/jigsaw/1.glb")
    b.ask("/api/jigsaw/1.glb?bases=true")
    st = {
        "profile": "generic",
        "width": 220,
        "depth": 220,
        "height": 250,
        "nozzle": 0.4,
        "layer": 0.2,
        "capacity": 4,
        "changer": True,
        "confirmed": True,
        "sample": False,
        "owned": ["#000000", "#ffffff", "#c12e1f", "#f2c75c"],
        "locked": [],
        "override": [],
    }
    b.ask("/api/release/print/preview", st)
    for k in ("fit", "multicolor"):
        c, o = b.ask("/api/release/print/" + k, st)
        if c == 200:
            print("    ", [i.filename for i in zipfile.ZipFile(io.BytesIO(o)).infolist()])
    jpg = open(S + "/z/stage/examples/summer.jpg", "rb").read()
    n = json.loads(b.ask("/api/release/input", jpg, "PUT", "application/octet-stream")[1])["name"]
    a.ask("/api/release/input/" + n, want=404)
    saved = a.ask("/api/release/project.zip")[1]
    b.ask("/api/release/open", saved, "POST", "application/octet-stream")
    th.join()
    print("-- clearance model once ready")
    t = time.time()
    while a.ask("/api/jigsaw/1.glb?clearance=true", want=None)[0] != 200 and time.time() - t < 400:
        pass
    c, o = a.ask("/api/jigsaw/1.glb?clearance=true")
    assert o[:4] == b"glTF"
    a.ask("/gradio_api/info", want=None)
    if local:
        print(
            "rss MB",
            int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(p.pid)])) // 1024,
            "| session folders",
            len(glob.glob("/tmp/twisting-squares/session-*")),
        )
finally:
    if local:
        p.send_signal(signal.SIGINT)
        p.wait(30)
        print("after shutdown, session folders left:", len(glob.glob("/tmp/twisting-squares/session-*")))
print("FAILS", fails)
