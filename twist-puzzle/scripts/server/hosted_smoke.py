import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import json, subprocess, sys, tempfile, time, urllib.request, urllib.error, io, zipfile

app, port = sys.argv[1], 7861
base = f"http://127.0.0.1:{port}"
log = open(sys.argv[2], "w")


class Session:
    def __init__(s):
        s.cookie = None

    def ask(s, path, body=None, method=None, ctype="application/json", raw=False):
        data = body if isinstance(body, bytes) else None if body is None else json.dumps(body).encode()
        h = {"Content-Type": ctype}
        if s.cookie:
            h["Cookie"] = s.cookie
        t = time.time()
        try:
            with urllib.request.urlopen(
                urllib.request.Request(base + path, data=data, headers=h, method=method), timeout=300
            ) as r:
                if r.headers.get("Set-Cookie"):
                    s.cookie = r.headers["Set-Cookie"].split(";")[0]
                    s.full = r.headers["Set-Cookie"]
                out, code = r.read(), r.status
        except urllib.error.HTTPError as e:
            out, code = e.read(), e.code
        print(
            f"{code} {time.time() - t:6.1f}s {len(out):>9} {method or ('POST' if data else 'GET'):4} {path}  {out[:110] if code >= 400 else out[:4]}"
        )
        return code, out


with tempfile.TemporaryDirectory() as d:
    p = subprocess.Popen(
        [app + "/.venv/bin/python", "-m", "server.release", "--hosted", "--port", str(port), "--data", d],
        cwd=app,
        stdout=log,
        stderr=log,
    )
    try:
        a, b = Session(), Session()
        for _ in range(100):
            try:
                urllib.request.urlopen(base + "/")
                break
            except urllib.error.HTTPError:
                break
            except OSError:
                time.sleep(0.3)
        for path in ("/", "/play/"):
            a.ask(path)
        a.ask("/api/release")
        print("cookie flags:", a.full.split(";", 1)[1])
        code, out = a.ask("/api/release/create", {"a": {"source": "example-a"}, "b": {"source": "example-b"}})
        seed = json.loads(out)["seed"]
        a.ask("/api/model", {})
        a.ask(f"/api/jigsaw/{seed}.glb")
        a.ask(f"/api/jigsaw/{seed}.glb?bases=true")
        a.ask(f"/api/jigsaw/{seed}.glb?clearance=true")
        base_set = {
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
        a.ask("/api/release/print/preview", base_set)
        for kind in ("fit", "multicolor"):
            code, out = a.ask(f"/api/release/print/{kind}", base_set)
            if code == 200:
                print("   ", [(i.filename, i.file_size) for i in zipfile.ZipFile(io.BytesIO(out)).infolist()])
        code, saved = a.ask("/api/release/project.zip")
        print("-- second session: must not see the first one's work")
        code, out = b.ask("/api/release")
        print("    project:", json.loads(out)["project"])
        b.ask("/api/model", {})
        b.ask(f"/api/candidates/{seed}/a.png")
        jpg = open(app + "/examples/summer.jpg", "rb").read()
        code, out = b.ask("/api/release/input", jpg, "PUT", "application/octet-stream")
        name = json.loads(out)["name"]
        a.ask(f"/api/release/input/{name}")
        b.ask("/api/release/open", saved, "POST", "application/octet-stream")
        b.ask("/api/model", {})
        print("rss MB:", int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(p.pid)])) // 1024)
    finally:
        p.terminate()
        p.wait(20)
