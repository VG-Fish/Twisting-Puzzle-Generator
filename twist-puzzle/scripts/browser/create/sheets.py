import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
import workdir  # finds the app and the other scripts

from PIL import Image


def sheet(out, names, gap=30):
    ims = [Image.open(n + ".png").convert("RGB") for n in names]
    W = sum(i.width for i in ims) + gap * (len(ims) + 1)
    H = max(i.height for i in ims) + 2 * gap
    s = Image.new("RGB", (W, H), "#888")
    x = gap
    for i in ims:
        s.paste(i, (x, gap))
        x += i.width + gap
    s.save(out)


sheet("s-phone1.png", ["1-start-390", "2-half-390", "4-preview-390", "5-preview-half-390", "6-print-390"])
sheet("s-320.png", ["1-start-320", "3-crop-320", "4-preview-320", "6-print-320", "7-printer-320"])
sheet("s-land.png", ["1-start-844", "4-preview-844"])
sheet("s-desk2.png", ["2-half-1280", "5-preview-half-1280"])
