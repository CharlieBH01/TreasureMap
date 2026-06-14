from dataclasses import dataclass, field
import math as Math
from typing import Optional
import eurocodepy.ec3 as ec3

@dataclass
class Material:
    name:str
    density: Optional[float] = None
    conductivity: Optional[float] = None
    resistance: Optional[float] = None
    E: Optional[float] = None
    CO2: Optional[float] = None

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
    R_centre: float = field(init = False)
    R_T: float = field(init = False)
    U_centre: float = field(init = False)
    R_si: float = 0.13######## review this
    R_se: float = 0.13######## review this
    EC: Optional[float] = None  # Embodied Carbon (kg CO2e); calculated in sustainability module

@dataclass
class Slab:
    L_slab: float
    ThermalBridge: float  # W/mK for a typical shelf angle thermal bridge
    h_wall: float
    deltaU: float = field(init = False)

@dataclass
class Profile_C:
    depth      : float
    gauge      : float
    flangeWidth: float
    mass_per_m : Optional[float] = None   # kg/m — computed from area × density in lookupSection()
    I_y        : Optional[float] = None   # Ixx Effective (m⁴) — set by lookupSection()

@dataclass
class SFS:
    location:str
    h_wall: float
    steel: Material
    spacingHor: float
    sectionHor: Profile_C
    sectionVert: Profile_C
    insulation: Optional[Layer] = None
    spacingLoaded: Optional[float] = None # loaded stud spacing for structural calcs (m); defaults to spacingHor
    EC: Optional[float] = None  # Embodied Carbon (kg CO2e); calculated in sustainability module
    h_sfs: Optional[float] = None # height of the SFS, only required if location is infill
    n_studs_hor: Optional[int] = None # number of horizontal studs; required if infill (or oversail without spacing)
    studSpacingVert: Optional[float] = None # vertical spacing of horizontal studs (m); drives n_studs_hor when oversail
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
        self.Frac_web = self.Frac_web_hor + self.Frac_web_vert ## review this
        self.Frac_insul = 1 - self.Frac_web
        self.web_resistance: float = self.sectionVert.depth/self.steel.conductivity
        if self.insulation is not None and self.insulation.material.conductivity != 0 and self.insulation.thickness != 0:
            self.insulation.resistance = self.insulation.thickness/self.insulation.material.conductivity
        else:
            self.insulation.resistance = 0.180
        if self.location == "oversail":
            self.h_sfs = self.h_wall
        elif self.location == "infill" and self.h_sfs is None:
            raise ValueError("The SFS is currently an infill and requires you to set the height of the SFS!")

@dataclass
class Fixing:
    diameter: float
    conductivity: float

    def __post_init__(self):
        self.Area = self.calcArea()

    def calcArea(self) -> float:
        return Math.pi*(self.diameter/2)**2

@dataclass
class FixingArrangement:
    fixing: Fixing
    spacing_Hor: float
    spacing_Vert: float
    layer_penetrated: int
    buildup: BuildUp
    deltaU: float = field(init = False)
    def __post_init__(self):
        self.d_1 = self.buildup.layers[self.layer_penetrated].thickness
        self.R_1 = self.buildup.layers[self.layer_penetrated].material.resistance
        self.n_f: float = 1/(self.spacing_Hor * self.spacing_Vert) # fixing density

@dataclass
class Bracket:
    Chi_b: float = field(init = False)

@dataclass
class BracketArrangement:
    bracket: Bracket
    spacing_bracket_vert: float
    spacing_bracket_hor: float
    deltaU:float = field(init = False)
    def __post_init__(self):
        self.freq_bracket = self.calcfreq_bracket()
    def calcfreq_bracket(self) -> float:
        if self.spacing_bracket_vert != 0 and self.spacing_bracket_hor != 0:
            return 1/(self.spacing_bracket_vert*self.spacing_bracket_hor)
        else:
            return None

@dataclass
class Facade:
    buildup: Optional[BuildUp] = None
    slab: Optional[Slab] = None
    fixingArrangement: Optional[FixingArrangement] = None
    bracketArrangement: Optional[BracketArrangement] = None
    U_centre: float = field(init = False)
    U_total: float = field(init = False)