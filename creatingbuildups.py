import models.Geometries2 as Geo
import models.ThermalCalcs as Thermal

layers = [
    Geo.Layer("Cladding panel", position=0, thickness=0.004, conductivity=200.0),
    Geo.Layer("Ventilated cavity", position=1, thickness=0.040, conductivity=0.18),
    Geo.Layer("Breather membrane", position=2, thickness=0.001, conductivity=0.20),
    Geo.Layer("External sheathing", position=3, thickness=0.0125, conductivity=0.23),
    Geo.Layer("Insulation between studs", position=4, thickness=0.100, conductivity=0.036),
    Geo.Layer("Internal sheathing", position=5, thickness=0.0125, conductivity=0.23),
]

sfs = Geo.SFS(
    flangeWidth=0.025,
    studDepth=0.150,
    insulationDepthStuds=0.100,
    studSpacingVert=0.600,
    studGauge=1.5,
    studSpacingHor=0.400,
)

buildup = Geo.BuildUp(layers=layers, claddingType="Rainscreen", backingType="SFS", sfs=sfs)
buildup.R_T = Thermal.calcR_T(buildup)
buildup.R_centre = Thermal.calcR_centre(buildup)
buildup.U_centre = Thermal.calcRtoU(buildup.R_centre)
print(f"R_T: {buildup.R_T:.4f} m²K/W")
print(f"R_centre: {buildup.R_centre:.4f} m²K/W")
print(f"U_centre: {buildup.U_centre:.4f} W/m²K")

slab = Geo.Slab(
    L_slab=0.200,
    ThermalBridge=0.05,
    h_wall=2.500,
)

deltaU_slab = Thermal.calcdeltaU_slab(slab)
print(f"Delta U from slab: {deltaU_slab:.4f} W/m²K")

fixing = Geo.Fixing(
    conductivity=50.0, # W/mK for steel
    diameter=0.010, # 10 mm diameter
)

fixingArrangement = Geo.FixingArrangement(
    fixing=fixing,
    n_f=4, # number of fixings
    layer_penetrated=4, # assuming the fixing penetrates the insulation layer
    buildup=buildup
)

deltaU_f = Thermal.calcdeltaU_f(fixingArrangement=fixingArrangement)
print(f"Delta U from fixings: {deltaU_f:.4f} W/m²K")


rainscreenBracket = Geo.Bracket()
rainscreenBracketArrangement = Geo.BracketArrangement(bracket=rainscreenBracket, spacing_bracket_vert=0.600, spacing_bracket_hor=0.400)
