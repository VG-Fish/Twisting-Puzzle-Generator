"""Flattened Bambu system profiles (inherits + include)."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

import json
from pathlib import Path

R = Path.home() / "Applications/BambuStudio.app/Contents/Resources/profiles/BBL"
IDX = {k: {} for k in ("machine", "process", "filament")}
for k in IDX:
    for f in (R / k).rglob("*.json"):
        try:
            d = json.loads(f.read_text())
        except Exception:
            continue
        IDX[k][d.get("name", f.stem)] = d


def flat(kind, name):
    d = IDX[kind][name]
    o = flat(kind, d["inherits"]) if d.get("inherits") else {}
    for i in d.get("include", []):
        o.update(
            {k: v for k, v in flat(kind, i).items() if k not in ("name", "type", "from", "instantiation", "setting_id")}
        )
    o.update({k: v for k, v in d.items() if k not in ("inherits", "include")})
    return o
