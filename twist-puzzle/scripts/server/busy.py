import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import json, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error

app, port = sys.argv[1], 7862
base = f"http://127.0.0.1:{port}"


def call(path, body=None, cookie=None, timeout=40):
    h = {"Content-Type": "application/json"} | ({"Cookie": cookie} if cookie else {})
    try:
        with urllib.request.urlopen(
            urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(), headers=h),
            timeout=timeout,
        ) as r:
            return r.status, r.read(), (r.headers.get("Set-Cookie") or "").split(";")[0]
    except urllib.error.HTTPError as e:
        return e.code, e.read(), ""


ex = {"a": {"source": "example-a"}, "b": {"source": "example-b"}}
with tempfile.TemporaryDirectory() as d:
    p = subprocess.Popen(
        [app + "/.venv/bin/python", "-m", "server.release", "--hosted", "--port", str(port), "--data", d], cwd=app
    )
    try:
        for _ in range(100):
            try:
                call("/")
                break
            except OSError:
                time.sleep(0.3)
        A, B = call("/api/release")[2], call("/api/release")[2]
        print("A create", call("/api/release/create", ex, A)[0])

        def slow():
            try:
                call("/api/jigsaw/1.glb?clearance=true", None, A)
            except OSError:
                pass

        threading.Thread(target=slow, daemon=True).start()
        time.sleep(2)
        t = time.time()
        code, out, _ = call("/api/release/create", ex, B)
        print(f"B create during A's download: {code} after {time.time() - t:.1f}s {out[:120]}")
    finally:
        p.kill()
        p.wait()
