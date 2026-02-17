from dataclasses import dataclass, field
import math as Math
from typing import Optional

@dataclass
class Layer:
    name: str
    position: int
    thickness: float
    conductivity: float
    factor: float = 1.0
    def __post_init__(self):
        if self.conductivity != 0 and self.thickness != 0:
            self.resistance: float = self.factor * self.thickness / (self.conductivity)
        else:
            self.resistance: float = None

@dataclass
class BuildUp:
    layers: list[Layer]
    claddingType: str
    backingType: str
    sfs: Optional[SFS] = None
    R_centre: float = field(init = False)
    R_T: float = field(init = False)
    U_centre: float = field(init = False)

@dataclass
class Slab:
    L_slab: float
    ThermalBridge: float  # W/mK for a typical shelf angle thermal bridge
    h_wall: float
    

@dataclass
class SFS:
    flangeWidth: float
    studDepth: float
    insulationDepthStuds: float
    studSpacingVert: float
    studGauge: float
    studSpacingHor: float
    def __post_init__(self):
        self.Frac_web_hor = self.flangeWidth / self.studSpacingHor
        self.Frac_web_vert = self.flangeWidth / self.studSpacingVert
        self.Frac_web = self.Frac_web_hor + self.Frac_web_vert ## review this
        self.web_resistance: float = self.studDepth/50 # conductivity of steel is 50 W/mK
        if self.insulationDepthStuds != 0.0:
            self.insul_resistance: float = self.insulationDepthStuds/0.035 #Conductivity of insulation is 0.035 W/mK
        else:
            self.insul_resistance: float = 0.180

@dataclass
class Fixing:
    diameter: float
    conductivity: float

    def __post_init__(self):
        self.A_f = self.calcA_f()

    def calcA_f(self) -> float:
        return Math.pi*(self.diameter/2)**2

@dataclass
class FixingArrangement:
    fixing: Fixing
    n_f: int
    layer_penetrated: int
    buildup: BuildUp

    def __post_init__(self):
        self.d_1 = self.buildup.layers[self.layer_penetrated].thickness
        self.R_1 = self.buildup.layers[self.layer_penetrated].resistance

@dataclass
class Bracket:
    Chi_b: float = field(init = False)
    deltaU_b: float = field(init = False)

@dataclass
class BracketArrangement:
    bracket: Bracket
    spacing_bracket_vert: float
    spacing_bracket_hor: float
    deltaU_b:float = field(init = False)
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
    rainscreenBracketArrangement: Optional[BracketArrangement] = None