"""P1S files: tiles.3mf (three filaments) and test-and-pins.3mf (chocolate only)."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from b7 import *
from core.twist import lugs
from core.tiles import build_tile, cyl

O = W / "final"
O.mkdir(parents=True, exist_ok=True)
GRAY, WHITE = 1.3, 1.75
CORE = dict(
    wall_loops="2",
    sparse_infill_density="60%",
    sparse_infill_pattern="zig-zag",
    top_shell_layers="0",
    bottom_shell_layers="0",
)
RANGE = [
    (9.52, 10.64, {"sparse_infill_density": "25%"}),
    (10.64, 11.2, {**CORE, "top_shell_layers": "3", "top_shell_thickness": "0"}),
    (11.2, 20, CORE),
]  # shell under the grooves, so purge never shows there
SUP = {
    "support_type": "normal(auto)",
    "support_style": "snug",
    "raft_first_layer_expansion": "0",
    "independent_support_layer_height": "0",
}
PROC = {
    **SUP,
    "flush_into_infill": "1",
    "is_infill_first": "1",
    "sparse_infill_density": "10%",
    "sparse_infill_pattern": "gyroid",
    "filament_prime_volume": ["30"] * 3,
}
TOWER = (165, 219)


def pin(d, notches=0):
    m = build_pin(replace(Q, pin=d))
    for k in range(notches):
        m -= Manifold.cube([1, 0.9, 3]).translate([1.75, -0.45, -1]).rotate([0, 0, 120 * k])
    return m


def corner(r, c, i):
    sx, sy, L = lugs(r, c)[i]
    h = Q.tile / 2
    t = build_tile(r, c, Q).translate([-sx * h, -sy * h, 8.96])
    m = t ^ Manifold.cube([16.2, 16.2, 14]).translate([-12 if sx > 0 else -4.2, -12 if sy > 0 else -4.2, -1])
    b = (
        cyl(0, 0, 3.6, 7.0, 8.9)
        if L == 0
        else cyl(0, 0, 4.4, 8.3, 9.6) + cyl(0, 0, 4.76 if L % 2 else 3.6, (3 - L) * 2.24 + 0.3, (3 - L) * 2.24 + 1.9)
    )
    return m, b


def grid(ms, n, x0, y0, dx=7.0, dy=7.0):
    return [m.translate([x0 + i % n * dx, y0 - i // n * dy, 0]) for i, m in enumerate(ms)]


if __name__ == "__main__":
    import pickle

    name = sys.argv[1]
    if name == "tiles":
        project(
            O / "2-tiles.3mf",
            pickle.load(open(W / f"body{GRAY}-{WHITE}.pkl", "rb")),
            config(TOWER, PROC),
            RANGE,
            block=blockers(),
        )
        f = O / "2-tiles.3mf"
    else:
        cs = [corner(0, 0, 0), corner(0, 1, 0), corner(1, 1, 0), corner(0, 1, 2)]
        X = [(-33 + 22 * i, 14) for i in range(4)]
        B = [b.translate([x, y, 0]) for (_, b), (x, y) in zip(cs, X) if b]
        pins = {
            "pins 3.18 (use these first)": grid([pin(3.18)] * 28, 14, -45.5, -8),
            "pins 3.08 (1 notch)": grid([pin(3.08, 1)] * 4, 4, -45.5, -24),
            "pins 3.28 (2 notches)": grid([pin(3.28, 2)] * 4, 4, -10.5, -24),
            "pins 3.38 (3 notches)": grid([pin(3.38, 3)] * 2, 4, 24.5, -24),
        }
        one = {
            **SUP,
            "is_infill_first": "1",
            "enable_prime_tower": "0",
            "sparse_infill_density": "10%",
            "sparse_infill_pattern": "gyroid",
        }
        if name == "test":
            f = O / "1-test-corners-and-pins.3mf"
            body = [mesh_of([m.translate([x, y, 0]) for (m, _), (x, y) in zip(cs, X)] + sum(pins.values(), []))]
            project(f, body, config(TOWER, one), block=mesh_of(B))
        else:
            f = O / f"spare-pins-{name}.3mf"
            project(
                f,
                [mesh_of(grid([pin(float(name), {"3.08": 1, "3.28": 2}[name])] * 26, 13, -42, 3.5))],
                config(TOWER, one),
            )
    rc, d = slice_(f, f"final-{name}")
    print(name, rc)
    if rc:
        print((d / "log").read_text()[-700:])
        sys.exit()
    h = (d / "plate_1.gcode").read_text(errors="ignore")[:2500]
    U, ch = usage(d)
    print(
        re.search(r"total estimated time: (.*)", h)[1],
        re.search(r"weight \[g\] : (.*)", h)[1],
        "changes",
        ch,
        {k: round(sum(v), 2) for k, v in U.items()},
    )
    print([l[:160] for l in (d / "log").read_text().split("\n") if "error" in l.lower() or "float" in l.lower()][:5])
