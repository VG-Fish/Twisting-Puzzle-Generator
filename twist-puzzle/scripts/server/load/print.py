import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

import sys, time, json
import httpx

c = httpx.Client(base_url=sys.argv[1], timeout=200)
r = c.get("/api/release")
tok = r.headers["set-cookie"].split("=")[1].split(";")[0]
h = {"cookie": f"twisting_workspace={tok}"}
m = c.post("/api/release/create", headers=h, json={"a": {"source": "example-a"}, "b": {"source": "example-b"}}).json()
base = dict(
    width=220, depth=220, height=250, nozzle=0.4, layer=0.2, capacity=4, changer=True, confirmed=True, sample=False
)
for name, more, act in (
    ("preview sample 4", dict(sample=True), "preview"),
    (
        "preview 8 own of 4",
        dict(owned=["#ffffff", "#000000", "#e4bd68", "#9d432c", "#0a2989", "#118844", "#888888", "#dd2222"]),
        "preview",
    ),
    ("fit", {}, "fit"),
    ("multicolor 4", dict(owned=["#ffffff", "#000000", "#e4bd68", "#9d432c"]), "multicolor"),
):
    t = time.perf_counter()
    r = c.post(f"/api/release/print/{act}?r={m['revision']}", headers=h, json={**base, **more})
    print(
        name,
        r.status_code,
        f"{time.perf_counter() - t:.1f}s",
        len(r.content) // 1024,
        "KB",
        r.text[:120] if r.status_code != 200 else "",
    )
