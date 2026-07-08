"""General façade domain types shared across all façade systems.

Layer/BuildUp/Material and the facade-level aggregates live here; the
system-specific pieces (SFS, mullion/curtain-wall, glass) live in sibling
modules and are wired together by the package __init__.

`from __future__ import annotations` keeps every cross-module type reference
(e.g. BuildUp.sfs: Optional[SFS]) a string, so this module imports nothing from
its siblings and the package has no import cycle.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math as Math
from typing import Optional


@dataclass
class Material:
    name: str
    density: Optional[float] = None
    conductivity: Optional[float] = None
    resistance: Optional[float] = None
    E: Optional[float] = None
    CO2: Optional[float] = None
    allowable_stress: Optional[float] = None  # Pa — used by the curtain-wall stress check


@dataclass
class Layer:
    name: str
    position: int
    thickness: float
    material: Optional[Material] = None
    resistance: Optional[float] = None
    factor: float = 1.0

    def __post_init__(self):
        if self.material.resistance is None:
            if self.material.conductivity != 0 and self.thickness != 0 and self.material.resistance is None:
                self.material.resistance = self.factor * self.thickness / (self.material.conductivity)
            else:
                self.material.resistance = None


@dataclass
class BuildUp:
    layers: list[Layer]
    claddingType: str
    backingType: str
    sfs: Optional[SFS] = None
    R_centre: float = field(init=False)
    R_T: float = field(init=False)
    U_centre: float = field(init=False)
    R_si: float = 0.13  ######## review this
    R_se: float = 0.13  ######## review this
    EC: Optional[float] = None  # Embodied Carbon (kg CO2e); calculated in sustainability module


@dataclass
class Slab:
    L_slab: float
    ThermalBridge: float  # W/mK for a typical shelf angle thermal bridge
    h_wall: float
    deltaU: float = field(init=False)


@dataclass
class Fixing:
    diameter: float
    conductivity: float

    def __post_init__(self):
        self.Area = self.calcArea()

    def calcArea(self) -> float:
        return Math.pi * (self.diameter / 2) ** 2


@dataclass
class FixingArrangement:
    fixing: Fixing
    spacing_Hor: float
    spacing_Vert: float
    layer_penetrated: int
    buildup: BuildUp
    deltaU: float = field(init=False)

    def __post_init__(self):
        self.d_1 = self.buildup.layers[self.layer_penetrated].thickness
        self.R_1 = self.buildup.layers[self.layer_penetrated].material.resistance
        self.n_f: float = 1 / (self.spacing_Hor * self.spacing_Vert)  # fixing density


@dataclass
class Bracket:
    Chi_b: float = field(init=False)


@dataclass
class BracketArrangement:
    bracket: Bracket
    spacing_bracket_vert: float
    spacing_bracket_hor: float
    deltaU: float = field(init=False)

    def __post_init__(self):
        self.freq_bracket = self.calcfreq_bracket()

    def calcfreq_bracket(self) -> float:
        if self.spacing_bracket_vert != 0 and self.spacing_bracket_hor != 0:
            return 1 / (self.spacing_bracket_vert * self.spacing_bracket_hor)
        else:
            return None


@dataclass
class Facade:
    buildup: Optional[BuildUp] = None
    slab: Optional[Slab] = None
    fixingArrangement: Optional[FixingArrangement] = None
    bracketArrangement: Optional[BracketArrangement] = None
    # System-specific structure (exactly one is populated per façade type)
    curtain_wall: Optional[StickSystemCurtainWall] = None
    glass: Optional[GlassBuildUp] = None
    U_centre: float = field(init=False)
    U_total: float = field(init=False)
