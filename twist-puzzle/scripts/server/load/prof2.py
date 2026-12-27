import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

import cProfile, gzip, json, pstats, struct, sys, tempfile, time
from io import BytesIO
from pathlib import Path

from PIL import Image
from core import project
from core.config import load
from export.glb import puzzle_glb
from export.jigsaw import model_glb

root = Path(tempfile.mkdtemp())
path = project.create(
    root, tuple(Path(f"examples/{n}.jpg").read_bytes() for n in ("summer", "winter")), ((0.5, 0.5, 1), (0.5, 0.5, 1))
)
config = load(path / "config.json")
seed = int((path / "seed").read_text())
a, b = ((path / f"{v}.png").read_bytes() for v in "ab")
print("picture", Image.open(BytesIO(a)).size, len(a) // 1024, "KB")


def sizes(name, b, s):
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20 : 20 + n])
    im = {i["bufferView"] for i in j.get("images", [])}
    views = j["bufferViews"]
    print(
        name,
        f"{s:.2f}s",
        len(b) // 1024,
        "KB; images KB",
        [(i["mimeType"], views[i["bufferView"]]["byteLength"] // 1024) for i in j["images"]],
        "geometry KB",
        sum(v["byteLength"] for i, v in enumerate(views) if i not in im) // 1024,
        "json KB",
        n // 1024,
        "meshes",
        len(j["meshes"]),
        "gzip KB",
        len(gzip.compress(b, 5)) // 1024,
    )


def model():
    return puzzle_glb(
        config.puzzle,
        *(Image.open(BytesIO(d)).convert("RGB") for d in (a,)),
        walls=Image.open(BytesIO(b)).convert("RGB"),
        ridges="v",
    )


raw = getattr(model_glb, "__wrapped__", model_glb)
if __name__ == "__main__":
    for name, f in {
        "model": model,
        "jigsaw": lambda: raw(config, seed, a, b),
        "jigsaw full": lambda: raw(config, seed, a, b, full_color=True),
    }.items():
        f()
        pr = cProfile.Profile()
        t = time.perf_counter()
        out = f()
        s = time.perf_counter() - t
        sizes(name, out, s)
        pr.runcall(f)
        o = __import__("io").StringIO()
        pstats.Stats(pr, stream=o).sort_stats("tottime").print_stats(9)
        print("\n".join(l[:120] for l in o.getvalue().splitlines()[7:18]))
    from export import release_models as rm

    ja, jb = rm.jpeg(a), rm.jpeg(b)
    t = time.perf_counter()
    rm.jpeg(a)
    print("jpeg", time.perf_counter() - t, len(ja) // 1024, len(jb) // 1024)
    for kind in ("preview", "loose", "bases"):
        rm.model(kind, config, seed, ja, jb)
        t = time.perf_counter()
        out = rm.model(kind, config, seed, ja, jb)
        s = time.perf_counter() - t
        t = time.perf_counter()
        z = gzip.compress(out, 4)
        print(
            kind,
            f"{s * 1000:.0f} ms",
            len(out) // 1024,
            "KB, gzip",
            len(z) // 1024,
            "KB in",
            f"{(time.perf_counter() - t) * 1000:.0f} ms",
        )
