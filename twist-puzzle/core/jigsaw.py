"""Shared jigsaw cuts and their clearance on the pinned square mechanism."""

from collections import defaultdict
from functools import lru_cache
from itertools import combinations
from random import Random

import numpy as np
from manifold3d import CrossSection, JoinType

from core.clearance import verify_hardware
from core.tiles import build_tile
from core.twist import pose, sign


def _tab():
    """A rounded knob with a narrow neck, sampled along six cubic curves."""
    start = (-0.34, 0)
    curves = (
        ((-0.17, 0), (-0.08, -0.04), (-0.095, 0.066)),
        ((-0.10, 0.099), (-0.165, 0.134), (-0.163, 0.171)),
        ((-0.16, 0.218), (-0.084, 0.248), (0, 0.248)),
        ((0.084, 0.248), (0.16, 0.218), (0.163, 0.171)),
        ((0.165, 0.134), (0.10, 0.099), (0.095, 0.066)),
        ((0.08, -0.04), (0.17, 0), (0.34, 0)),
    )
    points = [start]
    t = np.arange(1, 9)[:, None] / 8
    for a, b, end in curves:
        points.extend((1 - t)**3 * start + 3 * (1 - t)**2 * t * a + 3 * (1 - t) * t**2 * b + t**3 * end)
        start = end
    return np.asarray(points)


TAB = _tab()


def outlines(p, seed):
    """Counterclockwise XY outlines in board coordinates, in row-major order from upper left.

    Each internal cut is generated just once. Its neighbor walks the same points in reverse.
    """
    random = Random(seed)

    def edge(start, end, inside):
        start, end = np.asarray(start), np.asarray(end)
        if not inside:
            return np.array([start, end])
        shift = random.uniform(-0.055, 0.055)
        width = random.uniform(0.88, 1.05)
        depth = random.uniform(0.88, 1.05) * random.choice([-1, 1])
        along = end - start
        across = np.array([-along[1], along[0]])
        body = start + (0.5 + shift + width * TAB[:, :1]) * along + (depth * TAB[:, 1:]) * across
        return np.vstack([start, body, end])

    x = (np.arange(p.cols + 1) - p.cols / 2) * p.tile
    y = (p.rows / 2 - np.arange(p.rows + 1)) * p.tile
    horizontal = [[edge((x[c], y[r]), (x[c + 1], y[r]), 0 < r < p.rows) for c in range(p.cols)]
                  for r in range(p.rows + 1)]
    vertical = [[edge((x[c], y[r]), (x[c], y[r + 1]), 0 < c < p.cols) for c in range(p.cols + 1)]
                for r in range(p.rows)]
    return [np.concatenate([vertical[r][c][:-1], horizontal[r + 1][c][:-1],
                            vertical[r][c + 1][:0:-1], horizontal[r][c][:0:-1]])
            for r, c in np.ndindex(p.rows, p.cols)]


def footprints(p, seed):
    """Actual footprints of the loose solids, after seam clearance and edge trimming."""
    sheet = CrossSection.square([p.cols * p.tile - p.face_gap, p.rows * p.tile - p.face_gap], center=True)
    return [CrossSection([points]).offset(-p.face_gap / 2, JoinType.Round, quality=32) ^ sheet
            for points in outlines(p, seed)]


def _local_footprints(p, cuts):
    for (r, c), cut in zip(np.ndindex(p.rows, p.cols), cuts, strict=True):
        x, y, _ = pose(r, c, 0, p)
        yield r, c, cut.translate([-x, -y])


def matching_bases(p, seed, *, cuts=None):
    """Pinned carriers with the same body outlines as their ridge caps."""
    for r, c, cut in _local_footprints(p, footprints(p, seed) if cuts is None else cuts):
        yield r, c, build_tile(r, c, p, footprint=cut)


# East, north, west, south in local coordinates. Side tangents point counterclockwise.
NORMALS = np.asarray([(1, 0), (0, 1), (-1, 0), (0, -1)])


def _seam_cycles(p):
    """Group local sides that have to share a profile in either closed pose."""
    neighbors = defaultdict(set)
    outside = set()
    for r, c in np.ndindex(p.rows, p.cols):
        for direction, (dx, dy) in enumerate(NORMALS):
            rr, cc = r - int(dy), c + int(dx)
            for quarter_turn in (0, 1):
                side = (r, c, (direction - quarter_turn * sign(r, c)) % 4)
                if 0 <= rr < p.rows and 0 <= cc < p.cols:
                    other = (rr, cc, (direction + 2 - quarter_turn * sign(rr, cc)) % 4)
                    neighbors[side].add(other)
                else:
                    outside.add(side)

    visited = set()
    for side in sorted(neighbors):
        if side in visited:
            continue
        component = {side}
        pending = [side]
        while pending:
            attached = neighbors[pending.pop()] - component
            component.update(attached)
            pending.extend(attached)
        visited.update(component)
        if component.isdisjoint(outside):
            yield component


def _rounded_footprints(p, profiles, scale):
    half = p.tile / 2
    wave = np.linspace(-1, 1, 33)
    bump = (1 + np.cos(np.pi * wave)) / 2
    cuts = []
    for r, c in np.ndindex(p.rows, p.cols):
        points = []
        for side, normal in enumerate(NORMALS):
            tangent = NORMALS[(side + 1) % 4]
            points.append(half * (normal - tangent))
            if (r, c, side) in profiles:
                width, depth = profiles[r, c, side]
                points.extend((half + scale * depth * bump[:, None]) * normal
                              + (width * wave[:, None]) * tangent)
        x, y, _ = pose(r, c, 0, p)
        cuts.append(CrossSection([np.asarray(points)]).offset(-p.face_gap / 2, JoinType.Round, quality=32)
                    .translate([x, y]))
    return cuts


@lru_cache(maxsize=4)
def clearance_design(p, seed):
    """Make seeded jigsaw seams and keep only a design certified over the full twist."""
    random = Random(seed)
    cycles = list(_seam_cycles(p))
    if not cycles:
        raise ValueError("This grid has no internal seam cycles for a jigsaw that closes in both poses.")

    profiles = {}
    for cycle in cycles:
        width = p.tile * random.uniform(0.20, 0.24)
        depth = p.tile * random.uniform(0.12, 0.17)
        for r, c, side in cycle:
            # Mating tiles have opposite signs and their local sides have the same parity,
            # so one side of the seam bulges outward by exactly what the other removes.
            profiles[r, c, side] = (width, depth * sign(r, c) * (1 if side % 2 else -1))

    for scale in (1, 0.75, 0.5, 0.25):
        cuts = _rounded_footprints(p, profiles, scale)
        carriers = list(matching_bases(p, seed, cuts=cuts))
        try:
            # Each plate fills its cap's projected footprint. Clearance between the
            # plates also rules out cap collisions above them. Pins sit below the caps.
            clearance = verify_hardware(p, carriers)
        except ValueError as error:
            failure = str(error)
            continue
        report: dict[str, object] = {**clearance}
        report.update(seam_cycles=len(cycles), rounded_seams=len(profiles) // 2,
                         tab_depth_mm=[round(v * scale, 3) for v in (min(abs(d) for _, d in profiles.values()),
                                                                     max(abs(d) for _, d in profiles.values()))])
        return cuts, report
    raise ValueError(f"Could not find a rounded outline with clearance. {failure}")


def twist_contacts(p, cuts):
    """Colliding pairs and marker positions at quarter-degree intervals from 0° to 90°.

    The plate under every cap fills its footprint at the same height. Positive-area
    overlap therefore guarantees a solid collision, whatever the ridges do above it.
    """
    local = list(_local_footprints(p, cuts))

    frames = []
    for degrees in np.linspace(0, 90, 361):
        moved = []
        for r, c, cut in local:
            x, y, turn = pose(r, c, degrees, p)
            moved.append(cut.rotate(turn).translate([x, y]))
        bounds = [cut.bounds() for cut in moved]
        hits = []
        for (i, a), (j, b) in combinations(enumerate(bounds), 2):
            if a[0] >= b[2] or b[0] >= a[2] or a[1] >= b[3] or b[1] >= a[3]:
                continue
            overlap = moved[i] ^ moved[j]
            if overlap.area() <= 1e-4:
                continue  # ignore numerical slivers at touching edges
            left, bottom, right, top = overlap.bounds()
            hits.append([i, j, round((left + right) / 2, 2), round((bottom + top) / 2, 2)])
        frames.append(hits)
    return frames
