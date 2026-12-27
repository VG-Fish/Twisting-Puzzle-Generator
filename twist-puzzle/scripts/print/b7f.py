import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from b7d import *

B = {
    **F,
    "sparse_infill_density": "10%",
    "sparse_infill_pattern": "gyroid",
    "is_infill_first": "1",
    "filament_prime_volume": ["30"] * 3,
}
C = lambda d, w=2, **k: R(wall_loops=w, sparse_infill_density=f"{d}%", **k)
if __name__ == "__main__":
    runs(
        [
            ("i2w45", 0.9, T, B, C(45), 1, {}),
            ("i2w70", 0.9, T, B, C(70), 1, {}),
            ("i2tw25", 0.9, T, {**B, "prime_tower_width": "25"}, C(60), 1, {}),
            ("i2norib", 0.9, T, {**B, "prime_tower_width": "25", "prime_tower_rib_wall": "0"}, C(60), 1, {}),
            ("i2gap", 0.9, T, {**B, "prime_tower_infill_gap": "250%"}, C(60), 1, {}),
        ],
        n=3,
    )
