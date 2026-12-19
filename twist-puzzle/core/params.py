"""Physical settings of the puzzle, and plain-language reasons a set can't be built."""

import math
from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Puzzle:
    rows: int = 4
    cols: int = 4
    tile: float = 50.0            # tile spacing (mm); picture = cols x rows tiles
    face_gap: float = 0.4         # gap between neighbouring faces
    plate: float = 3.0            # face plate thickness
    layer: float = 3.0            # height of one hinge layer
    layer_gap: float = 0.2        # air gap above each lug
    lug_radius: float = 5.0
    lug_clearance: float = 0.5    # space around each lug
    pin: float = 5.0              # pin diameter
    pin_grip: float = 0.05        # tight hole is this much smaller than the pin
    pin_slack: float = 0.3        # loose hole is this much bigger
    head: float = 7.0             # pin head diameter
    head_height: float = 1.0
    head_clearance: float = 0.4   # added to the head recess diameter
    min_wall: float = 1.2         # thinnest wall the printer can hold
    lid_plate: float = 1.2        # thickness of the lid, for puzzles that have one
    lid_play: float = 0.3         # space between the lid and the edge of the sheet
    ridge_width: float = 6.25     # about how wide each ridge of a ridged tile is; a whole number must fit
    ridge_height: float = 1.5     # how many times as high as it is wide
    ridge_lean: float = 8.0       # degrees the steep walls lean out over the next ridge; saw-blades only
    ridge_tip: float = 0.0        # how wide the tips of V-ridges are rounded (mm); 0 is sharp. Colour printers need about 0.8

    def problems(self):
        """Plain-language reasons these settings can't be built. Empty means OK."""
        return [message for message, _ in self.checks()]

    def checks(self):
        """The same reasons, each with the names of the settings to look at."""
        p, out = self, []
        def need(ok, msg, *names):
            if not ok:
                out.append((msg, names))
        odd = [f.name for f in fields(p) if f.type is float and not 0 <= getattr(p, f.name) <= 1000]
        need(not odd, "Every size must be between 0 and 1000 mm.", *odd)
        need(p.rows >= 2 and p.cols >= 2, "Use at least 2 rows and 2 columns.", "rows", "cols")
        if odd:
            return out  # the checks below would only repeat it
        need(min(p.face_gap, p.layer_gap, p.lug_clearance) >= 0.1, "Gaps and clearances must be at least 0.1 mm.",
             "face_gap", "layer_gap", "lug_clearance")
        need(p.plate >= 0.8, "The face plate must be at least 0.8 mm thick.", "plate")
        need(p.pin >= 1, "The pin must be at least 1 mm thick.", "pin")
        need(p.head_height >= 0.2, "The pin head must be at least 0.2 mm tall.", "head_height")
        need(p.pin_grip <= 0.3 and 0.1 <= p.pin_slack <= 1 and p.head_clearance >= 0.1, "Pin fit is out of range.",
             "pin_grip", "pin_slack", "head_clearance")
        need(p.head >= p.pin + 1, "The pin head must be at least 1 mm wider than the pin.", "head", "pin")
        need((p.head + p.head_clearance) / 2 + p.min_wall <= p.lug_radius, "The lug is too small for the pin head.",
             "lug_radius", "head", "head_clearance", "min_wall")
        need(p.pin + p.pin_slack < p.head + p.head_clearance, "The loose hole is wider than the head recess.",
             "pin", "pin_slack", "head", "head_clearance")
        need(p.layer - p.layer_gap - p.head_height - 0.2 >= p.min_wall, "The layer is too thin for the pin head.",
             "layer", "layer_gap", "head_height", "min_wall")
        need(2 * (p.lug_radius + p.lug_clearance) + p.face_gap + 8 <= p.tile, "The tile is too small for its hinges.",
             "tile", "lug_radius", "lug_clearance", "face_gap")
        need(p.lid_plate >= 0.8, "The lid must be at least 0.8 mm thick.", "lid_plate")
        need(0.1 <= p.lid_play <= 2, "The space around the lid must be 0.1 to 2 mm.", "lid_play")
        need(p.lug_radius + p.lug_clearance - p.lid_play >= p.min_wall, "The lid's rim is too thin.",
             "lid_play", "lug_radius", "lug_clearance", "min_wall")
        need(2 <= p.ridge_width <= 25, "The ridges must be 2 to 25 mm wide.", "ridge_width")
        need(p.ridge_height <= 2.5, "The ridges can be at most 2.5 times as high as they are wide.", "ridge_height")
        need(p.ridge_lean <= 15, "The steep walls can lean 0 to 15 degrees.", "ridge_lean")
        need(p.ridge_tip <= p.ridge_width / 4, "The rounded tips can be at most a quarter as wide as the ridges.", "ridge_tip", "ridge_width")
        # From a seat 45 degrees up, anything flatter than 45 degrees still shows after the twist.
        need(p.ridge_height > 2.5 or p.ridge_lean > 15 or p.ridge_height * (1 - math.tan(math.radians(p.ridge_lean))) > 1,
             "The ridges are too low to hide character A after the twist. Make them higher, or let the walls lean less.", "ridge_height", "ridge_lean")
        return out
