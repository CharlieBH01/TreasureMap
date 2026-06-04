from models.Geometries2 import Bracket, BracketArrangement, BuildUp, Layer, SFS, Slab, FixingArrangement, Facade, Material

def calcR_se(buildup: BuildUp) -> float:
    """
    Calculate the external surface thermal resistance.

    This method returns a standard value for the external surface thermal resistance, which is typically used in U-value calculations.

    Returns:
        float: The external surface thermal resistance in m²K/W.
    """
    if buildup.claddingType == "Ventilated Rainscreen":
        return 0.13
    elif buildup.claddingType == "Brick":
        return 0.04
    else:
        return None

def calcR_si() -> float:
    """
    Calculate the internal surface thermal resistance.

    This method returns a standard value for the internal surface thermal resistance, which is typically used in U-value calculations.

    Returns:
        float: The internal surface thermal resistance in m²K/W.
    """
    return 0.13

def calcRtoU(R: float) -> float:
    """
    Calculate the U-value of a building element.

    The U-value is a measure of thermal transmittance, indicating how well a building element conducts heat. 
    A lower U-value indicates better insulation properties.

    Returns:
        float: The calculated U-value in W/m²K.
    """
    if R != 0:
        return 1/R
    else:
        return None

def calcR_layer(layer: Layer) -> float:
    """
    Calculate the thermal resistance of a building element.

    Thermal resistance (R-value) is the measure of a material's ability to resist heat flow. 
    A higher R-value indicates better insulating properties.

    Returns:
        float: The calculated thermal resistance in m²K/W.
    """
    if layer.material.conductivity != 0 and layer.thickness !=0:
        return layer.factor * layer.thickness / (layer.material.conductivity)
    else:
        return None
    
def calcR_T(buildup: BuildUp) -> float:
    return sum(layer.material.resistance for layer in buildup.layers) + buildup.R_si + buildup.R_se

def calcR_centre(buildup: BuildUp) -> float:
    """
    Calculate the thermal resistance of a buildup.

    This method sums the thermal resistances of each layer in a buildup.

    Returns:
        float: The calculated thermal resistance of the buildup in m²K/W.
    """
    if buildup.backingType == "SFS" and buildup.sfs is not None:
        return calcR_centre_SFS(buildup.sfs, buildup.R_T, buildup.R_si)
    else:
        return buildup.R_T + buildup.R_si + buildup.R_se

def calcR_centre_SFS(sfs: SFS, R_T: float, R_si: float) -> float:
    """
    Calculate the corrected thermal resistance of a buildup.

    This method applies corrections based upon the type of wall that may affect the overall thermal resistance.

    Returns:
        float: The calculated corrected thermal resistance in m²K/W.
    """
    R_a = R_T + sfs.insulation.material.resistance
    R_b: float = R_T + sfs.web_resistance

    h_R_max = sfs.Frac_insul/R_a + sfs.Frac_web/R_b
    R_max = 1/h_R_max
    h_5 = sfs.Frac_insul/sfs.insulation.material.resistance + sfs.Frac_web/sfs.web_resistance ### this only applies to C sections, for box sections, the fraction will be different and the void will be subtracted
    R_5 = 1/h_5
    R_min = R_5 + R_T - R_si  # BRE Digest 465: lower limit excludes Rsi
    p = calcp(sfs=sfs, R_min=R_min, R_max=R_max)
    return p*R_max+(1-p)*R_min

def calcp(sfs:SFS,  R_min: float, R_max:float) -> float:
    """
    Calculate the influence factor.

    Returns:
        float: The calculated correction factor.
    """
    if sfs.insulation.thickness == 0.0: #Check if it is a warm frame wall, if so, the correction factor is 0.5 as per ISO 6946
        p: float = 0.5
    else:
        if sfs.sectionVert.flangeWidth <= 50e-3:
            p: float = 0.8*(R_min/R_max)+0.32 - 0.2*(600/(sfs.spacingHor*1000))-0.04*(sfs.sectionVert.depth*1000/100)
        else:
            p: float = 0.8*(R_min/R_max)+0.24 - 0.2*(600/(sfs.spacingHor*1000))-0.04*(sfs.sectionVert.depth*1000/100)
    return p

def calcdeltaU_f(fixingArrangement: FixingArrangement) -> float:
    """
    Calculates the thermal losses from the fixings
    """
    return 0.8*((fixingArrangement.fixing.conductivity*fixingArrangement.fixing.Area*fixingArrangement.n_f)/fixingArrangement.d_1) * ((fixingArrangement.R_1/fixingArrangement.buildup.R_centre)**2)

def calcdeltaU_b(bracketArrangement: BracketArrangement) -> float:
    return bracketArrangement.bracket.Chi_b * bracketArrangement.freq_bracket

def calcdeltaU_slab(slab: Slab) -> float: ## Only input the slab brackets
    return (slab.ThermalBridge*slab.L_slab)/(slab.L_slab*slab.h_wall) # losses from the angle at the slab

def calcU_centre(facade: Facade) -> float:
    """
    Calculates the Centre wall U_value.
    
    :return: Description
    :rtype: float
    """
    return facade.buildup.U_centre + facade.fixingArrangement.deltaU + facade.bracketArrangement.deltaU

def calcU_total(facade: Facade) -> float:
    """
    Calculates the final, total U_value.
    """
    return facade.U_centre + facade.slab.deltaU