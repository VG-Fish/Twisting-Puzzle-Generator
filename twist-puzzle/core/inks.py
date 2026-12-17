"""Two-ink tiles: flat tiles that show both pictures whole with no lid, if a blue lamp is switched on for the second.

Picture A is mostly in cyan ink and picture B in yellow. Yellow is dark under blue light and cyan is pale, so a blue lamp
picks out B. In daylight yellow is pale and cyan is dark, so there A is seen. B lies turned under A until the tiles twist,
so the lamp doesn't give it away by itself. Both pictures lose their own colours.

The inks are worked out together at every point. How bright it looks in daylight then depends on A alone, and how much
blue light it sends back depends on B alone. B still tints A blue and yellow in daylight.

Nothing here has been printed. Pictures are height x width x 3 arrays from 0 to 1.
"""
import numpy as np

from core.twist import twist

# How strongly a solid patch of each ink blocks red, green and blue light, as optical density. One published set of
# readings, from US patent 4553835. Another printer's inks will differ.
CYAN, YELLOW = np.array([1.50, 0.60, 0.18]), np.array([0.02, 0.12, 1.20])
EYE = np.array([0.2126, 0.7152, 0.0722])  # how bright red, green and blue light look
ROOM = 0.05                               # white light left in the room, as a share of the lamp's brightness
BANDS = (np.array([0, 0, 1]) + ROOM * EYE) / (1 + ROOM)  # what each colour adds to the brightness seen under the lamp
TINT = np.array([0.08, 0.25, 1.0])        # the lamp on screen. A real one looks deeper and dimmer


def sheet(a, b, rows, cols, strength):
    """The one printed sheet, as it looks in daylight before the twist. A stronger yellow makes B clearer under the lamp,
    and takes a little contrast from A and tints it more."""
    least, most = CYAN[2], CYAN[2] + strength * (YELLOW[2] - CYAN[2])  # how much blue light the two inks block between them
    blocked = -np.log10(_spread(_tones(twist(b, rows, cols, back=True)), 10 ** -most, 10 ** -least))
    # The brightest A can be where B is darkest, and the darkest it can be where B is lightest.
    bright = _spread(_tones(a), daylight(1, least) @ EYE, daylight(0, most) @ EYE)
    cyan = np.zeros_like(bright)
    for _ in range(12):  # Newton's method. It comes closer from one side only, so it can't overshoot
        light = daylight(cyan, blocked)
        steeper = -np.log(10) * light * (CYAN - YELLOW * CYAN[2] / YELLOW[2])
        cyan -= (light @ EYE - bright) / (steeper @ EYE)
    return to_screen(daylight(np.clip(cyan, 0, 1), blocked))


def daylight(cyan, blocked):
    """Red, green and blue light sent back by this much cyan, and as much yellow as it takes to block this much blue."""
    yellow = (blocked - cyan * CYAN[2]) / YELLOW[2]
    return 10 ** -(np.multiply.outer(cyan, CYAN) + np.multiply.outer(yellow, YELLOW))


def under_lamp(picture):
    """What the blue lamp makes of a picture, or of any part of it."""
    return to_screen((to_light(picture) @ BANDS)[..., None] * TINT)


def _tones(picture):
    """How light every point is, stretched to use the whole range. A few stray points may be cut off."""
    grey = picture @ np.array([0.299, 0.587, 0.114])
    low, high = np.percentile(grey, (1, 99))
    return np.clip((grey - low) / max(high - low, 1e-3), 0, 1)


def _spread(tones, dark, light):
    """Amounts of light from dark to light, in steps that look even."""
    return to_light(to_screen(dark) + tones * (to_screen(light) - to_screen(dark)))


def to_light(picture):
    """Screen values (sRGB) as amounts of light."""
    return np.where(picture <= 0.04045, picture / 12.92, ((np.maximum(picture, 0.04045) + 0.055) / 1.055) ** 2.4)


def to_screen(light):
    light = np.clip(light, 0, 1)
    return np.where(light <= 0.0031308, light * 12.92, 1.055 * np.maximum(light, 0.0031308) ** (1 / 2.4) - 0.055)
