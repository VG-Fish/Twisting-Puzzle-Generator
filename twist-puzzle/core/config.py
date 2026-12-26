"""All the settings of one project, kept in its config.json."""
import json
import math
import os
import re
from dataclasses import asdict, dataclass, field, fields
from operator import attrgetter
from pathlib import Path
from typing import TypeVar, cast

from core import filament
from core.params import Puzzle


@dataclass(frozen=True)
class Picture:
    prompt_a: str = "portrait of a deep-sea diver wearing a round brass diving helmet, head and shoulders, centered, facing forward"
    prompt_b: str = "portrait of an owl with big round eyes wearing a hooded navy cloak, head and shoulders, centered, facing forward"
    style: str = "storybook illustration, navy, brass and cream colours, bold simple shapes"
    avoid: str = "text, watermark, frame, border, grid, blurry, deformed"
    model: str = "stable-diffusion-v1-5/stable-diffusion-v1-5"
    size: int = 512               # working size (pixels), as if the puzzle were square
    balance: float = 0.5          # share of the work spent on A; the rest goes to B
    rough_steps: int = 500
    guidance: float = 100.0       # how hard the rough-in follows the prompt
    keep_noise: float = 0.1       # how much of the added noise the rough-in subtracts again
    clean_up: str = "together"    # both views agree on one picture as they are repainted, or "paper"
    rounds: int = 1               # clean-up rounds; more wash the colours out, except with "paper" (use 8)
    round_steps: int = 1000       # only used by "paper"
    strength_start: float = 0.8   # how freely image-to-image repaints, first round
    strength_end: float = 0.3     # and last round
    clean_guidance: float = 10.0  # how hard image-to-image follows the prompt
    clean_steps: int = 30
    image_a: str = ""             # the owner's own picture of A, a file in the project's inputs folder
    image_b: str = ""
    evenness: float = 0.7         # how far the colours of those pictures are brought together first
    contrast: float = 1.0         # how much contrast is brought back at the end, only with own pictures
    strength_own: float = 0.65    # used in place of strength_start with own pictures; higher shows both at once
    own: str = "inset"            # with two own pictures: "inset" makes one large and one small, "ridges" shows both whole on saw-blade tiles, "vridges" on diagonal V-ridges, "inks" shows both whole on flat tiles with a blue lamp, "keep" both the same size, "redraw" paints a new one
    smaller: str = "b"            # only for "inset": which one is small
    inset_size: float = 0.4       # only for "inset": how far across the puzzle the small one reaches
    centred: float = 0.3          # only for "inset": how much being in the middle counts against covering the large one
    yellow: float = 0.75          # only for "inks": how strong B's yellow ink is; more makes B clearer and tints A more
    lid: str = "none"             # only for "inset": "frame" puts the small one in the middle and adds a plug and a frame
    apart: float = 5.0            # only for "keep": 0 lays the two over each other, 5 or more puts them side by side
    touch_up: float = 0.0         # for "inset" and "keep": how freely the generator repaints at the end; 0 leaves it out

    @property
    def keeps(self):
        """Whether the owner's two pictures are used as they are, instead of painting a new one."""
        return self.own in ("inset", "ridges", "vridges", "inks", "keep") and bool(self.image_a and self.image_b)

    @property
    def insets(self):
        return self.keeps and self.own == "inset"

    @property
    def ridged(self):
        """Whether the tiles have ridged tops, with a picture of their own for each view."""
        return self.ridges is not None

    @property
    def ridges(self):
        """The shape of the ridges on the tiles, "saw" or "v" (see core/ridges.py), or None if the tiles are flat."""
        return {"ridges": "saw", "vridges": "v"}.get(self.own) if self.keeps else None

    @property
    def inked(self):
        """Whether each picture has an ink of its own, so that a blue lamp shows the second one."""
        return self.keeps and self.own == "inks"

    @property
    def lidded(self):
        """Whether the puzzle comes with a lid: a plug for one view and a frame for the other."""
        return self.insets and self.lid == "frame"

    @property
    def paints(self):
        """Whether the image model has anything to do."""
        return not self.keeps or self.touch_up > 0

    def text(self, view):
        prompt = self.prompt_a if view == "a" else self.prompt_b
        return ", ".join(part.strip() for part in (prompt, self.style) if part.strip())

    def tile_px(self, puzzle):
        """Pixels along one tile. The image model needs a multiple of 8, and is the only reason to stay small."""
        size = self.size if self.paints or not (self.insets or self.ridged or self.inked) else max(self.size, SHARP)
        return max(8, round(size / (puzzle.rows * puzzle.cols) ** 0.5 / 8) * 8)

    def problems(self):
        """Plain-language reasons these settings can't be used. Empty means OK."""
        return [message for message, _ in self.checks()]

    def checks(self):
        """The same reasons, each with the names of the settings to look at."""
        p, out = self, []
        def need(ok, msg, *names):
            if not ok:
                out.append((msg, names))
        need(p.prompt_a.strip(), "Describe character A.", "prompt_a")
        need(p.prompt_b.strip(), "Describe character B.", "prompt_b")
        for name in ("image_a", "image_b"):
            need(re.fullmatch(r"([0-9a-f]{16}\.png)?", getattr(p, name)), "Add your own pictures in the app, so they are kept in the inputs folder.", name)
        need(0 <= p.evenness <= 1 and 0 <= p.contrast <= 1, "Colour matching and contrast must be from 0 to 1.", "evenness", "contrast")
        need(p.model.strip(), "Name the image model to use.", "model")
        need(64 <= p.size <= 1024 and p.size % 8 == 0, "The working size must be 64 to 1024 pixels, in steps of 8.", "size")
        need(0 < p.balance < 1, "The balance must be between 0 and 1.", "balance")
        need(p.rough_steps >= 0 and p.rounds >= 0 and p.rough_steps + p.rounds > 0,
             "Use at least one rough-in step or clean-up round.", "rough_steps", "rounds")
        need(p.clean_up in ("together", "paper"), 'Clean-up must be "together" or "paper".', "clean_up")
        need(p.round_steps >= 1 and p.clean_steps >= 1, "Each clean-up round needs at least 1 step.", "round_steps", "clean_steps")
        need(0 < p.guidance <= 1000 and 0 < p.clean_guidance <= 1000, "Guidance must be above 0, up to 1000.",
             "guidance", "clean_guidance")
        need(0 <= p.keep_noise <= 1, "The noise share must be from 0 to 1.", "keep_noise")
        need(all(0 < s <= 1 for s in (p.strength_start, p.strength_end, p.strength_own)), "Image-to-image strength must be above 0, up to 1.",
             "strength_start", "strength_end", "strength_own")
        need(p.own in ("inset", "ridges", "vridges", "inks", "keep", "redraw"),
             'Your own pictures can be used with "inset", "ridges", "vridges", "inks", "keep" or "redraw".', "own")
        need(not (p.ridged and p.touch_up), "Ridged tiles only take pictures that are left as they are. Set the touch-up to 0.", "touch_up", "own")
        need(not (p.inked and p.touch_up), "Two-ink tiles only take pictures that are left as they are. Set the touch-up to 0.", "touch_up", "own")
        need(0.2 <= p.yellow <= 1, "The strength of the yellow ink must be from 0.2 to 1.", "yellow")
        need(p.smaller in ("a", "b"), 'The small picture must be "a" or "b".', "smaller")
        need(0.1 <= p.inset_size <= 0.7, "The small picture must reach from 0.1 to 0.7 of the way across.", "inset_size")
        need(0 <= p.centred <= 5, "The pull to the middle must be from 0 to 5.", "centred")
        need(p.lid in ("none", "frame"), 'The lid must be "none" or "frame".', "lid")
        need(not (p.lidded and p.touch_up), "A lid only fits pictures that are left as they are. Set the touch-up to 0.", "touch_up", "lid")
        need(0 <= p.apart <= 10, "How far apart your pictures are placed must be from 0 to 10.", "apart")
        need(p.touch_up == 0 or 0.05 <= p.touch_up <= 1, "The touch-up must be 0, or from 0.05 to 1.", "touch_up")
        return out


@dataclass(frozen=True)
class Making:
    """Choices about how things are made, which change neither the picture nor the solids."""
    batch: int = 8                # pictures in one batch
    paper: str = "letter"         # for the paper proof: "letter" or "a4"

    def checks(self):
        out = []
        if not 1 <= self.batch <= 100:
            out.append(("A batch can have 1 to 100 pictures.", ("batch",)))
        if self.paper not in ("letter", "a4"):
            out.append(('The paper must be "letter" or "a4".', ("paper",)))
        return out


@dataclass(frozen=True)
class Filament:
    """The picture in a few colours of filament, for a printer that changes filament (core/filament.py). Off at 0 colours,
    and it never changes the picture itself: only what is shown and printed."""
    colours: int = 0              # 0 keeps every colour of the picture; 2 to 8 shows and prints it in that many filaments
    filaments: str = ""           # your own filament colours as hex codes, such as "#ffffff #1a1a1a"; empty picks them from the picture
    narrowest: float = 0.8        # mm: no patch of one colour is narrower. Two lines of a 0.4 mm nozzle
    dot: float = 0.1              # mm: the colours are worked out in dots this size
    depth: float = 0.6            # mm: how deep the colours go into each face, in the print file. Three layers of 0.2 mm
    bed: float = 256.0            # mm: the shorter side of the printer's bed, to share the tiles out between plates

    @property
    def on(self):
        return self.colours > 0

    def problems(self):
        return [message for message, _ in self.checks()]

    def checks(self):
        out = []
        def need(ok, msg, *names):
            if not ok:
                out.append((msg, names))
        need(self.colours == 0 or filament.FEWEST <= self.colours <= filament.MOST,
             f"Use 0 filament colours to keep the picture as it is, or {filament.FEWEST} to {filament.MOST}.", "colours")
        try:
            given = filament.read_colours(self.filaments)
        except ValueError as e:
            out.append((str(e), ("filaments",)))
            given = []
        need(len(set(given)) == len(given), "Each filament colour can only be listed once.", "filaments")
        need(len(given) <= filament.MOST_GIVEN, f"List at most {filament.MOST_GIVEN} filament colours.", "filaments")
        need(not (self.on and given) or len(given) >= self.colours,
             f"List at least {self.colours} filament colours, or none to pick them from the picture.", "filaments", "colours")
        need(0.2 <= self.narrowest <= 5, "The narrowest patch of one colour must be 0.2 to 5 mm.", "narrowest")
        need(0.05 <= self.dot <= 0.5, "The dots for working out the colours must be 0.05 to 0.5 mm.", "dot")
        need(0.2 <= self.depth <= 2, "The colours must go 0.2 to 2 mm deep.", "depth")
        need(100 <= self.bed <= 1000, "The printer's bed must be 100 to 1000 mm.", "bed")
        return out


@dataclass(frozen=True)
class Config:
    puzzle: Puzzle = field(default_factory=Puzzle)
    picture: Picture = field(default_factory=Picture)
    making: Making = field(default_factory=Making)
    filament: Filament = field(default_factory=Filament)

    def problems(self):
        return [message for message, _ in self.checks()]

    def checks(self):
        """Every problem, with its settings named in full, such as "puzzle.tile"."""
        out = [(message, tuple(f"{group}.{name}" for name in names))
               for group in GROUPS for message, names in getattr(self, group).checks()]
        if self.picture.lidded and min(self.puzzle.rows, self.puzzle.cols) < 3:
            out.append(("A lid needs at least 3 rows and 3 columns.", ("picture.lid",)))
        f, p = self.filament, self.puzzle
        if f.on:
            for kind, reason in (("ridges", self.picture.ridges == "saw"), ("inks", self.picture.inked), ("lid", self.picture.lidded)):
                if reason:
                    out.append((filament.FLAT_ONLY[kind], ("filament.colours", "picture.lid" if kind == "lid" else "picture.own")))
            across = max(p.rows, p.cols) * p.tile
            if 0.05 <= f.dot <= 0.5 and across / f.dot > filament.MOST_DOTS:
                out.append((f"At {f.dot:g} mm a dot the sheet is {across / f.dot:.0f} dots across, and the most is {filament.MOST_DOTS}. "
                            f"Use dots of at least {math.ceil(across / filament.MOST_DOTS * 100) / 100:g} mm.", ("filament.dot",)))
            if f.depth >= p.plate:
                out.append(("The colours must go less deep than the face plate is thick.", ("filament.depth", "puzzle.plate")))
        return out


GROUPS = {"puzzle": Puzzle, "picture": Picture, "making": Making, "filament": Filament}
SHARP = 1536  # pixels along the puzzle when no image model is used; as much as is kept of the owner's pictures
OWN_ONLY = ("evenness", "contrast", "strength_own", "own", "smaller", "inset_size", "centred", "yellow", "lid", "apart", "touch_up")  # count only with own pictures


def changed(then: Config, now: Config) -> list[str]:
    """The settings that make a picture outdated: the grid, and everything about the picture."""
    names = ["puzzle.rows", "puzzle.cols"] + [f"picture.{f.name}" for f in fields(Picture)]
    if not any((c.picture.image_a, c.picture.image_b) != ("", "") for c in (then, now)):
        names = [name for name in names if name.removeprefix("picture.") not in OWN_ONLY]
    return [name for name in names if attrgetter(name)(then) != attrgetter(name)(now)]


def save(config: Config, path: Path | str) -> None:
    """Write beside the file, then swap it in, so a failed save can't damage the old one."""
    data = (json.dumps(asdict(config), indent=2, ensure_ascii=False) + "\n").encode()
    path = Path(path)
    part = path.with_name(f".{path.name}.part")
    part.write_bytes(data)
    os.replace(part, path)


def load(path: Path | str) -> Config:
    """Settings left out of the file keep their defaults."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ValueError(f"{path} isn't valid JSON: {e}") from None
    return read(data)


def read(data: object) -> Config:
    """Settings from plain data, such as a JSON file or a web request."""
    if not isinstance(data, dict):
        raise ValueError(f"The settings need to be in groups: {', '.join(GROUPS)}.")
    for name, values in data.items():
        if name not in GROUPS:
            raise ValueError(f"There is no group of settings called {name!r}. Use: {', '.join(GROUPS)}.")
        if not isinstance(values, dict):
            raise ValueError(f"{name} needs to be a group of settings, not {values!r}.")
    groups = cast(dict[str, dict[str, object]], data)
    return Config(puzzle=_fill(Puzzle, groups.get("puzzle", {})), picture=_fill(Picture, groups.get("picture", {})),
                  making=_fill(Making, groups.get("making", {})), filament=_fill(Filament, groups.get("filament", {})))


Settings = TypeVar("Settings", Puzzle, Picture, Making, Filament)


def _fill(kind: type[Settings], values: dict[str, object]) -> Settings:
    # Dataclasses also support string annotations, but these settings declare their types directly.
    kinds = {f.name: cast(type[float] | type[int] | type[str], f.type) for f in fields(kind)}
    accepted: dict[type, tuple[type | tuple[type, ...], str]] = {
        float: ((int, float), "a number"),
        int: (int, "a whole number"),
        str: (str, "text"),
    }
    out = {}
    for name, value in values.items():
        if name not in kinds:
            raise ValueError(f"There is no setting called {name!r}. Choose from: {', '.join(kinds)}.")
        field_type = kinds[name]
        allowed, wanted = accepted[field_type]
        if not isinstance(value, allowed) or isinstance(value, bool):
            raise ValueError(f"{name} needs {wanted}, not {value!r}.")
        try:
            converted = field_type(cast(str | int | float, value))
        except OverflowError:
            raise ValueError(f"{name} is too big.") from None
        if isinstance(converted, float) and not math.isfinite(converted):
            raise ValueError(f"{name} needs an ordinary number, not {value!r}.")
        if isinstance(value, str) and any("\ud800" <= letter <= "\udfff" for letter in value):
            raise ValueError(f"{name} has a character that can't be saved.")
        out[name] = converted
    return kind(**out)
