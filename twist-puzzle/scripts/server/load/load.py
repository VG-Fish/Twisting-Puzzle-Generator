"""Time each hosted request alone, then with several visitors at once."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

import sys, time, statistics as st
from concurrent.futures import ThreadPoolExecutor
import httpx

BASE = sys.argv[1]
N = int(sys.argv[2])


def visit(_):
    out = []
    with httpx.Client(base_url=BASE, timeout=180) as c:
        token = None

        def go(name, method, path, **k):
            t = time.perf_counter()
            r = c.request(method, path, headers={"cookie": f"twisting_workspace={token}"} if token else {}, **k)
            out.append((name, time.perf_counter() - t, r.status_code, len(r.content)))
            return r

        r = go("release", "GET", "/api/release")
        token = r.cookies.get("twisting_workspace") or r.headers["set-cookie"].split("=")[1].split(";")[0]
        go("catalog", "GET", "/api/catalog")
        for v in "ab":
            go("example", "GET", f"/api/example/{v}")
        r = go(
            "create", "POST", "/api/release/create", json={"a": {"source": "example-a"}, "b": {"source": "example-b"}}
        )
        if r.status_code != 200:
            print(r.text)
            return out
        rev, seed = r.json()["revision"], r.json()["seed"]
        for v in "ab":
            go("picture", "GET", f"/api/candidates/{seed}/{v}.png?r={rev}")
        go("model", "POST", f"/api/model?r={rev}", json={})
        go("jigsaw", "GET", f"/api/jigsaw/{seed}.glb?r={rev}")
        go("clearance", "GET", f"/api/jigsaw/{seed}.glb?clearance=true&r={rev}")
    return out


t = time.perf_counter()
with ThreadPoolExecutor(N) as pool:
    runs = list(pool.map(visit, range(N)))
print(f"{N} visitors in {time.perf_counter() - t:.1f}s")
names = dict.fromkeys(n for r in runs for n, *_ in r)
for n in names:
    rows = [x for r in runs for x in r if x[0] == n]
    print(
        f"{n:10} median {st.median(x[1] for x in rows):6.2f}s max {max(x[1] for x in rows):6.2f}s  {rows[0][3] / 1024:8.0f} KB  status {sorted({x[2] for x in rows})}"
    )
