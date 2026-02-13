import models.ThermalCalcs as Thermal


class Layer:
    def __init__(self, name: str, position: int, thickness: float, conductivity: float, factor: float = 1.0):
        self.name = name
        self.position = position
        self.thickness = thickness
        self.conductivity = conductivity
        self.factor = factor
        self.resistance = Thermal.calcR(thickness, conductivity, factor)

class BuildUp:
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

    def calcU_centre(self) -> float:
        R_centre: float = Thermal.calcR_centre(self.backingType, self.layers, self.claddingType, self.R_T, self.R_si, self.R_se)
        U_centre = Thermal.calcU_centre(self.calcU_buildup(), self.calcdeltaU_f(), self.calcdeltaU_b(), self.calcdeltaU_s())
        return U_centre
    
class SFS_Rainscreen_Buildup(BuildUp):
    def __init__(self, name: str, buildup: BuildUp, backingType: str, insulationDepthStuds: float, flangeWidth: float, studDepth: float):
        super().__init__(name, buildup.layers, buildup.resistances, backingType, buildup.claddingType)
        self.insulationDepthStuds = insulationDepthStuds
        self.flangeWidth = flangeWidth
        self.studDepth = studDepth
        self.U_centre = self.calcU_centre(self)

    def calcU_centre(self):
        R_centre = Thermal.calcR_centre_SFS(self.buildup, self.R_T, self.insulationDepthStuds, self.flangeWidth, self.studDepth)
        return Thermal.calcRtoU(R_centre)
    
class Facade:
    def __init__(self, name: str, buildup: BuildUp, backingType: str):
        self.name = name
        self.buildup = buildup
        #self.U_total = 
