"""Where the helper scripts read and write, and how they find the app and each other.

Results go to print-files/work, which git ignores. Set TWIST_WORK to use another folder.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = os.environ.get("TWIST_WORK") or str(ROOT.parent / "print-files" / "work")
for folder in ("audit", "b7", "page/img", "page2/img", "page3/img", "page4/img"):
    Path(WORK, folder).mkdir(parents=True, exist_ok=True)

for folder in ("", "scripts/pictures", "scripts/print", "scripts/print/audit", "scripts/server/load"):
    path = str(ROOT / folder)
    if path not in sys.path:
        sys.path.append(path)
