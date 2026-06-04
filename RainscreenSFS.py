from models.Geometries2 import Profile_C, Layer, Material, SFS, BuildUp, Slab, Fixing, FixingArrangement, Bracket, BracketArrangement, Facade
import models.ThermalCalcs as Thermal

def U_total(facade: Facade)-> float:
    
    

    facade.buildup.R_T = Thermal.calcR_T(facade.buildup)
    facade.buildup.R_centre = Thermal.calcR_centre(facade.buildup)
    facade.buildup.U_centre = Thermal.calcRtoU(facade.buildup.R_centre)

    

    facade.slab.deltaU = Thermal.calcdeltaU_slab(facade.slab)

    

    facade.fixingArrangement.deltaU = Thermal.calcdeltaU_f(fixingArrangement=facade.fixingArrangement)

    
    facade.bracketArrangement.deltaU = Thermal.calcdeltaU_b(bracketArrangement=facade.bracketArrangement)

    

    facade.U_centre = Thermal.calcU_centre(facade)
    facade.U_total = Thermal.calcU_total(facade)
    #print(f"R_centre: {buildup.R_centre:.4f} m²K/W")
    #print(f"U_centre: {buildup.U_centre:.3f} W/m²K")
    #print(f"Delta U from slab: {slab.deltaU:.4f} W/m²K")
    #print(f"Delta U from fixings: {fixingArrangement.deltaU:.4f} W/m²K")
    #print(f"Delta U from bracket: {rainscreenBracketArrangement.deltaU:.4f} W/m²K")
    #print(f"Centre U-value of the facade: {facade.U_centre:.4f} W/m²K")
    #print(f"Total U-value of the facade: {facade.U_total:.4f} W/m²K")

    return facade.U_total


