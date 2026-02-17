from dataclasses import dataclass
import math as Math

@dataclass
class Layer:
    thickness: float
    conductivity: float
    factor: float = 1.0

@dataclass
class BuildUpBase:
    claddingType: str
    backingType: str
    layers: list[Layer]
    
@dataclass
class SFSRainscreenBuildUp(BuildUpBase):
    claddingType: str = "Rainscreen"
    backingType: str = "SFS"
    layers: list[Layer]
    sfs: SFS

@dataclass
class Slab:
    L_slab: float
    ThermalBridge_slab: float
    h_wall: float
    spacing_bracket_slab_vert: float
    spacing_bracket_slab_hor: float

@dataclass
class SFS:
    flangeWidth: float
    studDepth: float
    insulationDepthStuds: float
    web_resistance: float
    insul_resistance: float
    studSpacingVert: float
    studGauge: float
    studSpacingHor: float
    studSpacingVert: float
    def __post_init__(self, flangeWidth:float, studSpacingVert: float, studSpacingHor: float, insulationDepthStuds:float):
        self.Frac_web_hor = flangeWidth / studSpacingHor
        self.Frac_web_vert = flangeWidth / studSpacingVert
        self.Frac_web = self.Frac_web_hor + self.Frac_web_vert ## review this
        self.SFS_web_resistance: float = self.studDepth/50 # conductivity of steel is 50 W/mK
        if insulationDepthStuds != 0.0:
            self.SFS_insul_resistance: float = self.insulationDepthStuds/0.035 #Conductivity of insulation is 0.035 W/mK
        else:
            self.SFS_insul_resistance: float = 0.180

@dataclass
class Fixing:
    diameter: float
    conductivity: float

    def __post_init__(self, diameter: float):
        self.A_f = self.calcA_f(diameter)

    def calcA_f(self) -> float:
        return Math.pi*(self.diameter/2)**2