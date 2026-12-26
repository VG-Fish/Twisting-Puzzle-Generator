"""Resolved palette preview and beta plate downloads."""
import math
from collections.abc import Sequence
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple

import numpy as np
import trimesh
from PIL import Image

from core import filament
from core.config import Config
from core.printer import PrintSettings
from export.bed import MARGIN, SPACING, capacity, check, pin_plates
from export.filament import mesh_of, on_bed, ridge_parts, write_3mf
from export.jigsaw_clearance import adjusted_pieces
from export.print3d import to_mesh


class Palette(NamedTuple):
    slots: tuple[str, ...]
    reduced: filament.OnRidges


def palette(config: Config, a: Image.Image, b: Image.Image, setup: PrintSettings, known: Sequence[str] = ()) -> Palette:
    """The spools that show both pictures best. `known` are the ones already found for these settings, to save the search."""
    inventory = setup.inventory
    if not inventory:
        raise ValueError("Add spool colors or try the sample palette.")
    locked = tuple(dict.fromkeys(code.lower() for code in setup.locked))
    other = [code for code in inventory if code not in locked]
    count = min(setup.slots, len(inventory)) - len(locked)
    p = config.puzzle
    size = (p.cols * 64, p.rows * 64)
    views = [im.resize(size, Image.Resampling.LANCZOS) for im in (a, b)]
    dot = max(.2, p.tile / 300)

    def evaluate(codes: tuple[str, ...]) -> Palette:
        return Palette(codes, filament.reduce_ridged(views[0], views[1], p, len(codes), codes, setup.nozzle, dot,
                                                      layer_height=setup.layer, on_printer=True, smooth=setup.smooth))

    if known or setup.override:
        return evaluate(tuple(dict.fromkeys(code.lower() for code in known or setup.override)))
    # Judge the sets by how close their colors are to the pictures. Then work out the best few as they would be printed.
    pixels = np.concatenate([np.asarray(view)[::4, ::4].reshape(-1, 3) for view in views])
    points, weights = filament.gather(pixels, filament.lab(pixels / 255))
    choices = filament.lab(filament.from_hex(inventory) / 255)
    distance = np.linalg.norm(points[:, None] - choices[None], axis=-1)
    fixed = [inventory.index(code) for code in locked]
    available = [inventory.index(code) for code in other]
    if math.comb(len(other), count) <= 24:
        sets = {(*fixed, *subset) for subset in combinations(available, count)}
    else:
        if fixed:
            selected = fixed.copy()
            for _ in range(count):
                selected.append(min((i for i in available if i not in selected),
                                    key=lambda i: weights @ distance[:, [*selected, i]].min(axis=1)))
        else:
            selected = filament.pick(points, weights, choices, count)
        sets = {tuple(sorted(selected))}
        for i in selected:
            if i not in fixed:
                sets.update(tuple(sorted((set(selected) - {i}) | {j})) for j in available if j not in selected)
    ranked = sorted(sets, key=lambda ids: (weights @ distance[:, list(ids)].min(axis=1), ids))[:8]

    def rank(result: Palette) -> tuple[float, float]:
        errors = result.reduced.view_errors
        return max(errors), sum(errors) / 2

    return min((evaluate(tuple(inventory[i] for i in ids)) for ids in ranked), key=rank)


def plates(config: Config, seed: int, setup: PrintSettings, colors: Palette | None) -> dict[str, bytes]:
    if not setup.confirmed:
        raise ValueError("Confirm the usable bed dimensions and build height first.")
    p = config.puzzle
    if colors and len(colors.slots) < 2:
        raise ValueError("Use at least two selected spools and a printer with two available slots.")
    if colors:
        # Conservative XY envelope includes the hinge lugs. Actual solids are checked below.
        width = depth = p.tile + 2 * p.lug_radius
    else:
        adjusted, _ = adjusted_pieces(config, seed)
        meshes = {(r, c): to_mesh(solid) for r, c, _, solid in adjusted}
        if any(not mesh.is_volume for mesh in meshes.values()):
            raise ValueError("An adjusted tile is not a closed solid.")
        width, depth, _ = np.max([mesh.extents for mesh in meshes.values()], axis=0)
    across, down = capacity(setup.width, width), capacity(setup.depth, depth)
    if min(across, down) < 1:
        raise ValueError(f"One tile needs {width:.1f} x {depth:.1f} mm plus {MARGIN:g} mm margins on every side.")

    files = {}
    notes = ["Twisting Squares print beta", f"Usable volume {setup.width:g} x {setup.depth:g} x {setup.height:g} mm",
             f"Nozzle {setup.nozzle:g} mm. Use fixed {setup.layer:g} mm layers, including the first layer.",
             "Print at 100% scale with the ridges facing up. Use supports everywhere under the tile lugs.",
             "Stand the pins on their heads. Remove support from the lugs and holes before assembly.",
             "Start with two neighboring tiles and a pin. Check the full turn before printing the sheet."]
    pin_files = list(pin_plates(p, setup))
    for name, scene in pin_files:
        files[name] = scene.export(file_type="3mf")
    if colors:
        notes.extend(["Assign the parts to the specified slots. Use a prime tower and verify the sliced layers.",
                      "Import as one object with multiple parts in Bambu Studio, OrcaSlicer or PrusaSlicer.",
                      "The base and pins use slot 1."])
        if setup.smooth:
            notes.append("Small color specks were smoothed away.")
        notes.extend(f"Slot {i + 1}  {code}" for i, code in enumerate(colors.slots))
    else:
        notes.append("Open each plate as models in Cura. These adjusted hinged pieces use one filament for the fit test.")

    with TemporaryDirectory() as work:
        for row in range(0, p.rows, down):
            for col in range(0, p.cols, across):
                groups = [[] for _ in colors.slots] if colors else []
                scene = trimesh.Scene()
                num_rows, num_cols = min(down, p.rows - row), min(across, p.cols - col)
                for i, r in enumerate(range(row, row + num_rows)):
                    for j, c in enumerate(range(col, col + num_cols)):
                        x = MARGIN + j * (width + SPACING)
                        y = MARGIN + (num_rows - i - 1) * (depth + SPACING)
                        if colors:
                            done = colors.reduced
                            base, parts = ridge_parts(r, c, done.strips[r, c], len(colors.slots), p, done.laid)
                            for k, solids in enumerate(parts):
                                for part in ([base, solids] if k == 0 else [solids]):
                                    if part is not None:
                                        placed = on_bed(part, x + width / 2, y + depth / 2, p, True)
                                        check(placed.bounding_box(), setup, "A square tile")
                                        groups[k].append(placed)
                        else:
                            mesh = meshes[r, c]
                            mesh.apply_translation([x, y, 0] - mesh.bounds[0])
                            check(mesh.bounds, setup, "An adjusted tile")
                            name = f"row-{r + 1}-column-{c + 1}"
                            scene.add_geometry(mesh, node_name=name, geom_name=name)
                name = f"tiles-{row // down * math.ceil(p.cols / across) + col // across + 1}.3mf"
                if colors:
                    file = Path(work) / name
                    bodies = [(f"Slot {k + 1}", code, mesh_of(group))
                              for k, (code, group) in enumerate(zip(colors.slots, groups, strict=True)) if group]
                    write_3mf(file, bodies, "Twisting Squares")
                    files[name] = file.read_bytes()
                else:
                    files[name] = scene.export(file_type="3mf")
                notes.append(f"{name}  Rows {row + 1}-{row + num_rows}, columns {col + 1}-{col + num_cols}.")
    if colors:
        notes.append("Use slot 1 for these pin plates: " + ", ".join(name for name, _ in pin_files))
    files["print-notes.txt"] = ("\n".join(notes) + "\n").encode()
    return files
