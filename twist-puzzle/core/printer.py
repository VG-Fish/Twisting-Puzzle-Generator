"""Offline printer profiles and the resolved settings shared by preview and export."""
from typing import Annotated, Self
from urllib.parse import quote

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.filament import MOST
from core.printer_catalog import MACHINES, REVISION, SOURCE

PROFILES: list[dict[str, str | int | float | None]] = [
    {"id": "generic", "name": "Generic / I'm not sure", "width": 220, "depth": 220, "height": 250, "changer": 1,
     "source": None, "revision": "Twisting Squares estimates"},
    {"id": "a1-mini", "name": "Bambu Lab A1 mini", "width": 180, "depth": 180, "height": 180, "changer": 4,
     "source": "https://cdn1.bambulab.com/documentation/Quick%20Start%20Guide%20for%20A1%20mini%20Combo.pdf#page=22",
     "revision": "A1 mini Combo Quick Start Guide, specifications"},
    {"id": "mk4s", "name": "Original Prusa MK4S", "width": 250, "depth": 210, "height": 220, "changer": 5,
     "source": "https://www.prusa3d.com/product/original-prusa-mk4s-3d-printer-kit/",
     "revision": "Manufacturer specifications, checked December 2026"},
]
LISTED = {"Bambu Lab A1 mini", "Prusa MK4S"}  # above, with the manufacturer's own figures
PROFILES += [{"id": name, "name": name, "width": width, "depth": depth, "height": height, "changer": 1,
              "source": SOURCE + quote(path), "revision": REVISION}
             for name, width, depth, height, path in MACHINES if name not in LISTED]
SAMPLE = ["#202020", "#faf7e8", "#a8442b", "#d9aa4e"]
Colour = Annotated[str, Field(pattern=r"^#[a-fA-F0-9]{6}$")]


class PrintSettings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    profile: str = Field(default="generic", max_length=80)
    width: float = Field(default=220, gt=10, le=1500)
    depth: float = Field(default=220, gt=10, le=1500)
    height: float = Field(default=250, gt=0, le=1500)
    nozzle: float = Field(default=.4, ge=.2, le=1.2)
    layer: float = Field(default=.2, ge=.08, le=.8)
    changer: bool = False
    capacity: int = Field(default=1, ge=1, le=32)
    confirmed: bool = False
    owned: list[Colour] = Field(default_factory=list, max_length=32)
    locked: list[Colour] = Field(default_factory=list, max_length=MOST)
    override: list[Colour] = Field(default_factory=list, max_length=MOST)
    sample: bool = False
    smooth: bool = False

    @property
    def slots(self) -> int:
        return min(self.capacity, MOST)

    @property
    def inventory(self) -> list[str]:
        return list(dict.fromkeys(code.lower() for code in (SAMPLE if self.sample else self.owned)))

    @model_validator(mode="after")
    def check_settings(self) -> Self:
        if self.profile not in {row["id"] for row in PROFILES}:
            raise ValueError("Select a printer profile.")
        if self.layer > .8 * self.nozzle + 1e-9:
            raise ValueError("Use a layer height at most 80% of the nozzle diameter.")
        for selected in (self.locked, self.override):
            if len(set(code.lower() for code in selected)) > self.slots:
                raise ValueError(f"Your machine has {self.slots} usable filament slots.")
            if any(code.lower() not in self.inventory for code in selected):
                raise ValueError("Selected and locked colors must come from your inventory.")
        if self.override and not set(map(str.lower, self.locked)) <= set(map(str.lower, self.override)):
            raise ValueError("Include the locked colors in the manual selection.")
        return self
