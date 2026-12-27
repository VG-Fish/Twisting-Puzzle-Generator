import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import ROOT

import subprocess, os, sys, signal, time, urllib.request, glob

S = sys.argv[1]
env = dict(
    os.environ,
    GRADIO_SERVER_PORT="7871",
    GRADIO_ANALYTICS_ENABLED="False",
    PYTHONDONTWRITEBYTECODE="1",
    PYTHONUNBUFFERED="1",
)
t = time.time()
p = subprocess.Popen(
    [S + "/z/venv/bin/python", "app.py"],
    cwd=S + "/z/stage2",
    stdout=open(S + "/gradio.log", "w"),
    stderr=subprocess.STDOUT,
    env=env,
    preexec_fn=lambda: signal.signal(signal.SIGINT, signal.default_int_handler),
)
try:
    while True:
        try:
            urllib.request.urlopen("http://127.0.0.1:7871/")
            break
        except OSError:
            time.sleep(0.2)
    print(f"up after {time.time() - t:.1f}s", flush=True)
    jobs = [
        subprocess.Popen(c, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for c in (
            [sys.executable, str(Path(__file__).with_name("gradio_smoke.py")), S, "http://127.0.0.1:7871"],
            ["node", str(ROOT / "scripts/browser/ui_z.mjs"), S + "/z/stage2", S],
        )
    ]
    for j in jobs:
        print(j.communicate(timeout=100)[0][-5500:], flush=True)
    print(
        "rss MB",
        int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(p.pid)])) // 1024,
        "sessions",
        len(glob.glob("/tmp/twisting-squares/session-*")),
    )
finally:
    p.send_signal(signal.SIGINT)
    p.wait(20)
    print("sessions left after shutdown:", len(glob.glob("/tmp/twisting-squares/session-*")))
