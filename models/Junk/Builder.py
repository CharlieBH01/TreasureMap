import Geometries2 as Geo
import ThermalCalcs as Thermal

class Slab:
    def __init__(self, slab: Geo.Slab):
        self.Geo = slab
        self.deltaU_s = Thermal.calcdeltaU_slab(self.Geo.L_slab, self.Geo.ThermalBridge_slab, self.Geo.h_wall)
        self.deltaU_b = Thermal.calcdeltaU_b(self.Geo.spacing_bracket_slab_vert, self.Geo.spacing_bracket_slab_hor)
        self.deltaU_slab = Thermal.calcdeltaU_slab(self.deltaU_s, self.deltaU_b)

class Layer:
    def __init__(self, layer: Geo.Layer):
        self.resistance = Thermal.calcR(layer.thickness, layer.conductivity, layer.factor)

class BuildUpBase:
    def __init__(self, buildupBase: Geo.BuildUpBase):
        self.Geo = buildupBase
        self.R_si = Thermal.calcR_si()
        self.R_se = Thermal.calcR_se(self.Geo.claddingType)
        self.R_T = Thermal.calcR_T(self.Geo.resistances)

class BuildUpDefault(BuildUpBase):
    def __init__(self, buildupBase: Geo.BuildUpBase):
        super().__init__(buildupBase)
        self.U_centre = self.calcU_centre(self)
    def calcU_centre(self) -> float:
        R_centre: float = Thermal.calcR_centre(self.Geo.backingType, self.Geo.layers, self.Geo.claddingType, self.R_T, self.R_si, self.R_se)
        U_total: float = Thermal.calcRtoU(R_centre)
        U_centre = Thermal.calcU_centre(U_total, self.deltaU_f(), self.deltaU_b(), self.deltaU_s())
        return U_centre

class SFS_Rainscreen_Buildup(BuildUpBase):
    def __init__(self, buildupbase: Geo.BuildUpBase, sfs: Geo.SFS):
        super().__init__(self, buildupbase)
        self.sfs = sfs
        self.U_centre = self.calcU_centre(self)

    def calcU_centre(self):
        R_centre = Thermal.calcR_centre_SFS(self.sfs, self.R_T)
        return Thermal.calcRtoU(R_centre)

class Facade:
    def __init__(self, name: str, buildup: BuildUpBase, slab: Slab):
        self.name = name
        self.buildup = buildup
        self.slab = slab
        self.U_total = Thermal.calcU_total(self.buildup.U_centre, self.slab.deltaU_slab)