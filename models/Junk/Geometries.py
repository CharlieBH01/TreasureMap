import models.ThermalCalcs as Thermal
class SFS:
    def __init__(self, studDepth:float, flangeWidth:float, studSpacingVert: float, studSpacingHor: float, studGauge: float, insulationDepthStuds:float):
        self.studDepth = studDepth
        self.flangeWidth = flangeWidth
        self.studSpacingVert = studSpacingVert
        self.studGauge = studGauge
        self.studSpacingHor = studSpacingHor
        self.insulationDepthStuds = insulationDepthStuds
        self.studSpacingVert = studSpacingVert
        self.Frac_web_hor = flangeWidth / studSpacingHor
        self.Frac_web_vert = flangeWidth / studSpacingVert
        self.Frac_web = self.Frac_web_hor + self.Frac_web_vert ## review this
        self.SFS_web_resistance: float = self.studDepth/50
        if insulationDepthStuds != 0.0:
            self.SFS_insul_resistance: float = self.insulationDepthStuds/0.035
        else:
            self.SFS_insul_resistance: float = 0.180
       
class Slab:
    def __init__(self, L_slab: float, ThermalBridge_slab: float,  h_wall: float, spacing_bracket_slab_vert: float, spacing_bracket_slab_hor: float):
        self.L_slab = L_slab
        self.ThermalBridge_slab = ThermalBridge_slab
        self.h_wall = h_wall
        self.spacing_bracket_slab_vert = spacing_bracket_slab_vert
        self.spacing_bracket_slab_hor = spacing_bracket_slab_hor

class Layer:
    def __init__(self, name: str, position: int, thickness: float, conductivity: float, factor: float = 1.0):
        self.name = name
        self.position = position
        self.thickness = thickness
        self.conductivity = conductivity
        self.factor = factor

class BuildUpBase:
    def __init__(self, name: str, layers: list, resistances: list, backingType: str, claddingType: str):
        self.name = name
        self.layers = layers
        self.resistances = resistances
        self.backingType = backingType
        self.claddingType = claddingType

class BuildUpDefault(BuildUpBase):
    def __init__(self, name: str, layers: list[Layer], backingType: str, claddingType: str):
        self.name = name
        self.layers = layers
        self.backingType = backingType
        self.claddingType = claddingType

class SFS_Rainscreen_Buildup(BuildUpBase):
    def __init__(self, name: str, buildupbase: BuildUpBase, sfs: SFS, backingType: str, insulationDepthStuds: float, flangeWidth: float, studDepth: float):
        super().__init__(name, buildupbase.layers, buildupbase.resistances, backingType, buildupbase.claddingType)
        self.sfs = sfs
        self.insulationDepthStuds = insulationDepthStuds
        self.flangeWidth = flangeWidth
        self.studDepth = studDepth

class Facade:
    def __init__(self, name: str, buildup: BuildUpBase, slab: Slab):
        self.name = name
        self.buildup = buildup
        self.slab = slab