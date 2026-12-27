import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from b7 import *


def R(**k):
    return [
        (
            10.64,
            20,
            {
                a: str(b)
                for a, b in {
                    **dict(top_shell_layers=0, bottom_shell_layers=0, sparse_infill_pattern="zig-zag"),
                    **k,
                }.items()
            },
        )
    ]


T = (165, 216)
F = {"flush_into_infill": "1"}
if __name__ == "__main__":
    runs(
        [
            ("f2w70", 0.9, T, F, R(wall_loops=2, sparse_infill_density="70%"), 1, {}),
            ("f2w95", 0.9, T, F, R(wall_loops=2, sparse_infill_density="95%"), 1, {}),
            ("f1w60", 0.9, T, F, R(wall_loops=1, sparse_infill_density="60%"), 1, {}),
            ("f1w95", 0.9, T, F, R(wall_loops=1, sparse_infill_density="95%"), 1, {}),
            ("tw20", 0.9, T, {**F, "prime_tower_width": "20"}, R(wall_loops=1, sparse_infill_density="80%"), 1, {}),
            (
                "pv15",
                0.9,
                T,
                {
                    **F,
                    "filament_prime_volume": ["15"] * 3,
                    "prime_tower_brim_width": "2",
                    "support_type": "normal(auto)",
                },
                R(wall_loops=1, sparse_infill_density="80%"),
                1,
                {},
            ),
            (
                "slim",
                0.9,
                T,
                {
                    **F,
                    "support_style": "tree_slim",
                    "support_interface_top_layers": "1",
                    "support_interface_bottom_layers": "0",
                },
                R(wall_loops=1, sparse_infill_density="80%"),
                1,
                {},
            ),
            (
                "base10",
                0.9,
                T,
                {
                    **F,
                    "sparse_infill_density": "10%",
                    "sparse_infill_pattern": "gyroid",
                    "support_on_build_plate_only": "1",
                },
                R(wall_loops=1, sparse_infill_density="80%"),
                1,
                {},
            ),
        ]
    )
