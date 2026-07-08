"""Rainscreen SFS (steel-frame system) domain types."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from models.geometry.general import Material, Layer


@dataclass
class Profile_C:
    depth: float
    gauge: float
    flangeWidth: float
    mass_per_m: Optional[float] = None   # kg/m — computed from area × density in lookupSection()
    I_y: Optional[float] = None          # Ixx Effective (m⁴) — set by lookupSection()


@dataclass
class SFS:
    location: str
    h_wall: float
    steel: Material
    spacingHor: float
    sectionHor: Profile_C
    sectionVert: Profile_C
    insulation: Optional[Layer] = None
    spacingLoaded: Optional[float] = None  # loaded stud spacing for structural calcs (m); defaults to spacingHor
    EC: Optional[float] = None  # Embodied Carbon (kg CO2e); calculated in sustainability module
    h_sfs: Optional[float] = None  # height of the SFS, only required if location is infill
    n_studs_hor: Optional[int] = None  # number of horizontal studs; required if infill (or oversail without spacing)
    studSpacingVert: Optional[float] = None  # vertical spacing of horizontal studs (m); drives n_studs_hor when oversail

    def __post_init__(self):
        if self.spacingLoaded is None:
            self.spacingLoaded = self.spacingHor
        # Oversailing walls are specified by stud spacing; infill walls by stud
        # count. Convert here so every downstream calc keeps reading
        # n_studs_hor / studSpacingVert unchanged.
        if self.location == "oversail" and self.studSpacingVert is not None:
            self.n_studs_hor = max(1, round(self.h_wall / self.studSpacingVert - 1))
        elif self.n_studs_hor is not None:
            self.studSpacingVert = self.h_wall / (self.n_studs_hor + 1)
        else:
            raise ValueError(
                "SFS requires n_studs_hor (infill) or studSpacingVert (oversail)."
            )
        self.Frac_web_hor = self.sectionHor.gauge / (self.h_wall / self.n_studs_hor)
        self.Frac_web_vert = self.sectionVert.gauge / self.spacingHor
        self.Frac_web = self.Frac_web_hor + self.Frac_web_vert  ## review this
        self.Frac_insul = 1 - self.Frac_web
        self.web_resistance: float = self.sectionVert.depth / self.steel.conductivity
        if self.insulation is not None and self.insulation.material.conductivity != 0 and self.insulation.thickness != 0:
            self.insulation.resistance = self.insulation.thickness / self.insulation.material.conductivity
        else:
            self.insulation.resistance = 0.180
        if self.location == "oversail":
            self.h_sfs = self.h_wall
        elif self.location == "infill" and self.h_sfs is None:
            raise ValueError("The SFS is currently an infill and requires you to set the height of the SFS!")
