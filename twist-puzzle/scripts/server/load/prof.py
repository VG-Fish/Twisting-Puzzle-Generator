import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

import cProfile, pstats, sys, time, json, struct, tempfile
from pathlib import Path

from server import release
from starlette.testclient import TestClient

app = release.create_app(Path(tempfile.mkdtemp()), hosted=True)
with TestClient(app, base_url="https://testserver") as c:
    c.get("/api/release")
    d = c.post("/api/release/create", json={"a": {"source": "example-a"}, "b": {"source": "example-b"}}).json()
    c.get(f"/api/jigsaw/{d['seed']}.glb")
    import threading

    # The work runs on a worker thread, so profile every thread.
    pr = cProfile.Profile()
    from export import jigsaw

    orig = release.model_glb

    def wrapped(*a, **k):
        return pr.runcall(orig, *a, **k)

    release.model_glb = wrapped
    t = time.perf_counter()
    g = c.get(f"/api/jigsaw/{d['seed']}.glb").content
    print("s", time.perf_counter() - t)
    m = c.post("/api/model", json={}).content
    pstats.Stats(pr).sort_stats("cumtime").print_stats(22)


def sizes(name, b):
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20 : 20 + n])
    im = {i["bufferView"] for i in j.get("images", [])}
    print(
        name,
        len(b) // 1024,
        "KB; images",
        [
            (j["images"][k]["mimeType"], j["bufferViews"][v["bufferView"]]["byteLength"] // 1024)
            for k, v in enumerate(j.get("images", []))
        ],
        "geometry",
        sum(v["byteLength"] for i, v in enumerate(j["bufferViews"]) if i not in im) // 1024,
        "KB",
        "meshes",
        len(j["meshes"]),
    )
    import gzip

    print("  gzip-5 whole:", len(gzip.compress(b, 5)) // 1024)


sizes("jigsaw", g)
sizes("model", m)
