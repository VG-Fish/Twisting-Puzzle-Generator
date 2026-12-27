import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from workdir import WORK

import sys

sys.dont_write_bytecode = True
import trimesh, zipfile, shutil, hashlib
from pathlib import Path
from dataclasses import replace
from server.release import USUAL
from core.tiles import build_tile, build_pin, hinges
from export.print3d import to_mesh

S = Path(WORK)
D = S / "v6new/twisting-squares-multicolor"
Q = replace(
    USUAL.puzzle,
    tile=30.85,
    ridge_width=30.85 / 5,
    plate=1.96,
    layer=2.24,
    lug_radius=3.6,
    pin=3.38,
    head=4.38,
    layer_gap=0.28,
    head_height=0.56,
)
n = sum({h.grip, h.loose} == {(0, 0), (0, 1)} for h in hinges(Q))
s = trimesh.Scene()
print("hinges between the two test tiles", n)
for c in (0, 1):
    m = to_mesh(build_tile(0, c, Q, "v"))
    m.apply_translation([5 + 19.025 + c * 46.05, 24.025, 4 * Q.layer])
    s.add_geometry(m, node_name=f"tile-{c + 1}", geom_name=f"tile-{c + 1}")
pin = to_mesh(build_pin(Q))
pin.apply_translation(-pin.bounds[0])
for i in range(n + 1):
    q = pin.copy()
    q.apply_translation([5 + i * 12.4, 52, 0])
    s.add_geometry(q, node_name=f"pin-{i + 1}", geom_name=f"pin-{i + 1}")
s.export(D / "test-first-2-tiles.3mf")
t = trimesh.load(D / "test-first-2-tiles.3mf")
print(t.extents.round(2), t.bounds.round(2).tolist(), {k: v.is_volume for k, v in t.geometry.items()})
(D / "print-notes.txt").write_text(f"""TWISTING SQUARES, 12.3 CM, SOL AND AYEON, 3 FILAMENTS

The picture is 123 x 123 mm. The round hinges stick out 3.4 mm past each side, so about 130 mm in all, 19.2 mm thick.

FILAMENTS
  Slot 1  Overture matte chocolate   #5a3e33   also the base and the pins, about 240 g if printed solid
  Slot 2  MatterHackers grey         #8c8f91   about 24 g, plus purging
  Slot 3  MatterHackers bone white   #e3dccb   about 20 g, plus purging
  The codes are estimates and only set how the slicer shows the colors.

FILES
  test-first-2-tiles.3mf   two neighboring tiles and {n + 1} pins, one color. Print this first.
  tiles-1.3mf              all 16 tiles, three colors
  pins.3mf                 all the pins and 2 spares, slot 1
  preview.png              both pictures as planned: Sol before the twist, Ayeon after

SETTINGS
1. Use a 0.4 mm nozzle and 0.28 mm layers, including the first. Leave adaptive layer height off.
2. If the slicer asks, load tiles-1.3mf as one object with several parts. Give each part its slot.
3. The tiles and pins need a bed at least 190 mm across, plus room for a prime tower. Use the tower.
4. Turn on Arachne walls (also called variable line width), so the thin lines print.
5. Turn on supports everywhere, for the lugs. The ridges need none and must face up.
6. Print at 100% size. Don't mirror anything. Pins stand on their heads.
7. Expect at least 60 filament changes, all in the ridges, from 10.64 mm up.
8. In the sliced preview, check that the dark lines on both faces are there before you print.

ASSEMBLY
Remove all support from around the lugs and inside the holes. On the bed the tiles lie as the picture does from the
front: top row at the back, left column on the left. Pin the two test tiles together and turn them all the way before
you print the rest. Don't mix these tiles or pins with v4 or v5.
""")
