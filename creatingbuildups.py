import models.Geometries2 as Geo
import models.ThermalCalcs as Thermal
import time
import eurocodepy.ec3 as ec3
from steelpy import aisc

time_start = time.time()
layers = [
    Geo.Layer("External Insulation (Penetrated)", position=0, thickness=0.3, conductivity=0.035),
    Geo.Layer("External Sheathing Board", position=1, thickness=0.0125, conductivity=0.187),
    Geo.Layer("Air Cavity (Well ventilated)", position=4, thickness=0.15, resistance = 0.13),
    Geo.Layer("Plasterboard", position=5, thickness=0.015, conductivity=0.25),
]



sectionHor = Geo.Profile_I("IPE300")
sectionHor = Geo.Profile_I("IPE300")

steel = ec3.Steel("S355")


sfs = Geo.SFS(
    insulationDepthStuds=0.150,
    h_wall = 3.5,
    n_studs_hor = 3,
    studSpacingHor=0.45,
    sectionHor=sectionHor,
    sectionVert=sectionVert
)

buildup = Geo.BuildUp(layers=layers, claddingType="Ceramic Open Jointed Rainscreen", backingType="SFS", sfs=sfs)
buildup.R_T = Thermal.calcR_T(buildup)
buildup.R_centre = Thermal.calcR_centre(buildup)
buildup.U_centre = Thermal.calcRtoU(buildup.R_centre)
#print(f"R_T: {buildup.R_T:.4f} m²K/W")
#print(f"R_centre: {buildup.R_centre:.4f} m²K/W")
#print(f"U_centre: {buildup.U_centre:.4f} W/m²K")

slab = Geo.Slab(
    L_slab=1.0,
    ThermalBridge=0.026,
    h_wall=3.5,
)

slab.deltaU = Thermal.calcdeltaU_slab(slab)
#print(f"Delta U from slab: {slab.deltaU:.4f} W/m²K")

fixing = Geo.Fixing(
    conductivity=17.0,
    diameter=0.005,
)

fixingArrangement = Geo.FixingArrangement(
    fixing=fixing,
    spacing_Hor = 0.6,
    spacing_Vert = 0.6,
    layer_penetrated=0, # assuming the fixing penetrates the insulation layer
    buildup=buildup
)

fixingArrangement.deltaU = Thermal.calcdeltaU_f(fixingArrangement=fixingArrangement)
#print(f"Delta U from fixings: {fixingArrangement.deltaU:.4f} W/m²K")

rainscreenBracket = Geo.Bracket()
rainscreenBracket.Chi_b = 0.028 # typical value for a bracket thermal bridge
rainscreenBracketArrangement = Geo.BracketArrangement(bracket=rainscreenBracket, spacing_bracket_vert=0.750, spacing_bracket_hor=0.600)
rainscreenBracketArrangement.deltaU = Thermal.calcdeltaU_b(rainscreenBracketArrangement)
#print(f"Delta U from bracket: {rainscreenBracketArrangement.deltaU:.4f} W/m²K")

facade = Geo.Facade(
    buildup=buildup,
    slab=slab,
    fixingArrangement=fixingArrangement,
    bracketArrangement=rainscreenBracketArrangement,
)

facade.U_centre = Thermal.calcU_centre(facade)
#print(f"Centre U-value of the facade: {facade.U_centre:.4f} W/m²K")
facade.U_total = Thermal.calcU_total(facade)
#print(f"Total U-value of the facade: {facade.U_total:.4f} W/m²K")

time_end = time.time()
print(f"Execution time: {time_end - time_start:.24f} seconds")