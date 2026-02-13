import models.ThermalCalcs as Thermal


class Layer:
    def __init__(self, name: str, position: int, thickness: float, conductivity: float, factor: float = 1.0):
        self.name = name
        self.position = position
        self.thickness = thickness
        self.conductivity = conductivity
        self.factor = factor
        self.resistance = Thermal.calcR(thickness, conductivity, factor)

class BuildUpBase:
    def __init__(self, name: str, layers: list, resistances: list, backingType: str, claddingType: str):
        self.name = name
        self.layers = layers
        self.resistances = resistances
        self.backingType = backingType
        self.claddingType = claddingType
        self.R_si = Thermal.calcR_si()
        self.R_se = Thermal.calcR_se(claddingType)
        self.U_centre = self.calcU_centre(self)
        self.R_T = Thermal.calcR_T(self.resistances)

class BuildUpDefault(BuildUpBase):
    def __init__(self, name: str, layers: list[Layer], backingType: str, claddingType: str):
        self.name = name
        self.layers = layers
        self.resistances = [layer.resistance for layer in layers]
        self.backingType = backingType
        self.claddingType = claddingType
        self.R_si = Thermal.calcR_si()
        self.R_se = Thermal.calcR_se(claddingType)
        self.U_centre = self.calcU_centre(self)
        self.R_T = Thermal.calcR_T(self.resistances)

    def calcU_centre(self) -> float:
        R_centre: float = Thermal.calcR_centre(self.backingType, self.layers, self.claddingType, self.R_T, self.R_si, self.R_se)
        U_centre = Thermal.calcU_centre(self.calcU_buildup(), self.calcdeltaU_f(), self.calcdeltaU_b(), self.calcdeltaU_s())
        return U_centre

class SFS_Rainscreen_Buildup(BuildUpBase):
    def __init__(self, name: str, buildupbase: BuildUpBase, sfs: SFS, backingType: str, insulationDepthStuds: float, flangeWidth: float, studDepth: float):
        super().__init__(name, buildupbase.layers, buildupbase.resistances, backingType, buildupbase.claddingType)
        self.sfs = sfs
        self.insulationDepthStuds = insulationDepthStuds
        self.flangeWidth = flangeWidth
        self.studDepth = studDepth
        self.U_centre = self.calcU_centre(self)

    def calcU_centre(self):
        R_centre = Thermal.calcR_centre_SFS(self.sfs, self.R_T)
        return Thermal.calcRtoU(R_centre)

class SFS:
    def __init__(self, SFS_web_layer: Layer, SFS_insul_layer: Layer, studDepth:float, flangeWidth:float, studSpacingVert: float, studSpacingHor: float, studGauge: float, insulationDepthStuds:float):
        self.SFS_web = SFS_web_layer
        self.SFS_insul = SFS_insul_layer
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
        self.deltaU_s = Thermal.calcdeltaU_slab(self.L_slab, self.ThermalBridge_slab, self.h_wall)
        self.deltaU_b = Thermal.calcdeltaU_b(self.spacing_bracket_slab_vert, self.spacing_bracket_slab_hor)
        self.deltaU_slab = Thermal.calcdeltaU_slab(self.U_s, self.deltaU_b)

class Facade:
    def __init__(self, name: str, buildup: BuildUpBase, slab: Slab):
        self.name = name
        self.buildup = buildup
        self.slab = slab
        self.U_total = Thermal.calcU_total(self.buildup.U_centre, self.slab.deltaU_slab)