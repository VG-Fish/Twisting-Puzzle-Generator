import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from b7f import *

if __name__ == "__main__":
    runs(
        [
            ("w175", "1.3-1.75", T, B, C(60), 1, {}),
            ("w220", "1.3-2.2", T, B, C(60), 1, {}),
            ("w175one", "1.3-1.75", T, B, C(60, 1), 1, {}),
        ],
        n=3,
    )
