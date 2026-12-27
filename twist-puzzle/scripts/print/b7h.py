import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from b7f import *

if __name__ == "__main__":
    X = {"block": blockers()}
    K = "1.3-1.75"
    N = {"support_type": "normal(auto)", "raft_first_layer_expansion": "0"}
    runs(
        [
            (
                "tr2",
                K,
                T,
                {
                    **B,
                    "tree_support_branch_diameter": "2",
                    "tree_support_brim_width": "0",
                    "raft_first_layer_expansion": "0",
                },
                C(60),
                1,
                {},
                X,
            ),
            ("nrm", K, T, {**B, **N}, C(60), 1, {}, X),
            ("snug", K, T, {**B, **N, "support_style": "snug", "support_object_xy_distance": "0.35"}, C(60), 1, {}, X),
        ],
        n=3,
    )
