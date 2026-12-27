import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import workdir  # finds the app and the other scripts

from PIL import Image
import glob, sys

S = sys.argv[1]
for p in ("android", "iphone"):
    a = [
        Image.open(f).convert("RGB")
        for f in sorted(
            glob.glob(f"{S}/art/{p}-pictures/*.png"),
            key=lambda f: int(f.split("-")[-1 if f.split("-")[-1][0].isdigit() else -2]) if 0 else f,
        )
    ]
    if not a:
        continue
    a = [i.resize((round(i.width * 1000 / i.height), 1000)) for i in a]
    o = Image.new("RGB", (sum(i.width + 10 for i in a), 1000), "red")
    x = 0
    for i in a:
        o.paste(i, (x, 0))
        x += i.width + 10
    o.save(f"{S}/{p}.jpg")
