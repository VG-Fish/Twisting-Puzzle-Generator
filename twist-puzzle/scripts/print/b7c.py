import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from b7 import *

R = lambda **k: [(10.64, 20, {"flush_into_infill": "1", **{a: str(b) for a, b in k.items()}})]
T = (165, 216)
if __name__ == "__main__":
    runs(
        [
            ("base", 99, T, {}, None, 1, {}),
            ("inf", 99, T, {}, R(), 1, {}),
            (
                "s2w50",
                0.9,
                T,
                {},
                R(wall_loops=2, sparse_infill_density="50%", top_shell_layers=0, bottom_shell_layers=0),
                1,
                {},
            ),
            (
                "s2w90",
                0.9,
                T,
                {},
                R(
                    wall_loops=2,
                    sparse_infill_density="90%",
                    top_shell_layers=0,
                    bottom_shell_layers=0,
                    sparse_infill_pattern="zig-zag",
                ),
                1,
                {},
            ),
            (
                "s1w90",
                0.9,
                T,
                {},
                R(
                    wall_loops=1,
                    sparse_infill_density="90%",
                    top_shell_layers=0,
                    bottom_shell_layers=0,
                    sparse_infill_pattern="zig-zag",
                ),
                1,
                {},
            ),
        ]
    )
