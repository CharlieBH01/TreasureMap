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

@dataclass
class Slab:
    L_slab: float
    ThermalBridge: float  # W/mK for a typical shelf angle thermal bridge
    h_wall: float
    deltaU: float = field(init = False)

@dataclass
class Profile_C:
    studDepth : float
    studGauge : float
    flangeWidth : float
    I_y : float = field(init = False)

@dataclass
class SFS:
    insulationDepth: float
    n_studs_hor: int
    h_wall: float
    
    studSpacingHor: float
    sectionHor: Profile_C # use | Profile_RHS
    sectionVert: Profile_C # use | Profile_RHS
    webConductivity: float = 50.0 # W/mK for steel
    insulConductivity: float = 0.035 # W/mK for insulation
    def __post_init__(self):
        self.studSpacingVert = self.h_wall / (self.n_studs_hor + 1)
        self.Frac_web_hor = self.sectionHor.studGauge / (self.h_wall / self.n_studs_hor)
        self.Frac_web_vert = self.sectionVert.studGauge / self.studSpacingHor
        self.Frac_web = self.Frac_web_hor + self.Frac_web_vert ## review this
        self.Frac_insul = 1 - self.Frac_web
        self.web_resistance: float = self.sectionVert.studDepth/self.webConductivity # conductivity of steel is 50 W/mK
        if self.insulationDepth != 0.0:
            self.insul_resistance: float = self.insulationDepth/self.insulConductivity #Conductivity of insulation is 0.035 W/mK
        else:
            self.insul_resistance: float = 0.180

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