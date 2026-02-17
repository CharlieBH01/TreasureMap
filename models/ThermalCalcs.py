from models.Geometries2 import BuildupBase, Layer, SFS, Slab, Fixing


def calcR_se(buildup: BuildupBase) -> float:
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
    if layer.conductivity != 0 and layer.thickness !=0:
        return layer.factor * layer.thickness / (layer.conductivity)
    else:
        return None
    
def calcR_T(buildup: BuildupBase) -> float:
    return sum(layer.resistance for layer in buildup.layers)

def calcR_centre(buildup: BuildupBase) -> float:
    """
    Calculate the thermal resistance of a buildup.

    This method sums the thermal resistances of each layer in a buildup.

    Returns:
        float: The calculated thermal resistance of the buildup in m²K/W.
    """
    if buildup.backingType != "SFS":
        buildup.R_centre = buildup.R_T + buildup.R_si + buildup.R_se
    else:
        buildup.R_centre = calcR_centre_SFS(buildup.sfs, buildup.R_T)
    return buildup.R_centre

def calcR_centre_SFS(sfs: SFS) -> float:
    """
    Calculate the corrected thermal resistance of a buildup.

    This method applies corrections based upon the type of wall that may affect the overall thermal resistance.

    Returns:
        float: The calculated corrected thermal resistance in m²K/W.
    """
    # Lookups:
    R_T = sfs.R_T
    R_internalcavity = 0.13
    R_a = R_T - sfs.web_resistance
    R_b: float = R_T - sfs.insul_resistance
    Fac_a: float = sfs.Frac_web
    Fac_b: float = 1 - sfs.Frac_web

    R_max = R_a + R_b
    h_5 = Fac_a/R_a + Fac_b/R_b
    R_5 = 1/h_5
    R_min = R_5 + R_T - R_internalcavity
    p = calcp(sfs=sfs, R_min=R_min, R_max=R_max)
    return p*R_max+(1-p)*R_min

def calcp(sfs:SFS,  R_min: float, R_max:float) -> float:
    """
    Calculate the influence factor.

    Returns:
        float: The calculated correction factor.
    """
    if sfs.insulationDepthStuds == 0.0:
        p: float = 0.5
    else:
        if sfs.flangeWidth <= 50e-3:
            p: float = 0.8*(R_min/R_max)+0.32-0.2*(600/sfs.flangeWidth)-0.04*(sfs.studDepth*10)
        else:
            p: float = 0.8*(R_min/R_max)+0.24-0.2*(600/sfs.flangeWidth)-0.04*(sfs.studDepth*10)
    return p

def calcdeltaU_f(fixing: Fixing, n_f:float, layer_penetrated: Layer, buildup: BuildupBase, ) -> float:
    """
    Calculates the thermal losses from the fixings
    """
    return 0.8*((fixing.conductivity*fixing.A_f*n_f)/fixing.d1)*((buildup.R_1/buildup.R_tot)**2)

def calcfreq_bracket(slab: Slab) -> float:
    if slab.spacing_bracket_slab_vert != 0 and slab.spacing_bracket_slab_hor != 0:
        return 1/(slab.spacing_bracket_slab_vert*slab.spacing_bracket_slab_hor)
    else:
        return None

def calcdeltaU_slab(slab: Slab, ThermalBridgeSlab: float) -> float: ## Only input the slab brackets
    deltaU_s = (ThermalBridgeSlab*slab.L_slab)/(slab.L_slab*slab.h_wall) # losses from the angle at the slab
    Chi_b: float = 0.054 # Must create a function from the spreadsheet
    freq_bracket: float = calcfreq_bracket(slab.spacing_bracket_slab_vert, slab.spacing_bracket_slab_hor)
    deltaU_b: float = Chi_b * freq_bracket
    return deltaU_s + deltaU_b

def calcU_centre(U_buildup: float, deltaU_f: float, deltaU_slab: float) -> float:
    """
    Calculates the Centre wall U_value.
    
    :return: Description
    :rtype: float
    """
    return U_buildup + deltaU_f + deltaU_slab

def calcU_total(U_centre: float, deltaU_slab: float) -> float:
    """
    Calculates the final, total U_value.
    """
    return U_centre + deltaU_slab