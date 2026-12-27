import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from b7d import *

B = {**F, "sparse_infill_density": "10%", "sparse_infill_pattern": "gyroid"}
C = R(wall_loops=1, sparse_infill_density="60%")
if __name__ == "__main__":
    runs(
        [
            ("if1", 0.9, T, {**B, "is_infill_first": "1"}, C, 1, {}),
            ("if1s11", 1.1, T, {**B, "is_infill_first": "1"}, C, 1, {}),
            ("pv25", 0.9, T, {**B, "is_infill_first": "1", "filament_prime_volume": ["25"] * 3}, C, 1, {}),
            (
                "nosup",
                0.9,
                T,
                {**B, "is_infill_first": "1", "filament_prime_volume": ["25"] * 3, "enable_support": "0"},
                C,
                1,
                {},
            ),
        ],
        n=2,
    )
