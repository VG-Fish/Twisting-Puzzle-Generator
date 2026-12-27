import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

import sys
from PIL import Image

out, h, *fs = sys.argv[1:]
ims = [Image.open(f).convert("RGB") for f in fs]
h = int(h)
ims = [i.resize((round(i.width * h / i.height), h)) for i in ims]
w = sum(i.width + 16 for i in ims)
s = Image.new("RGB", (w, h), "#e08")
x = 0
for i in ims:
    s.paste(i, (x, 0))
    x += i.width + 16
s.save(out)
