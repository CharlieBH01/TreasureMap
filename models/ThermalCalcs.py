def init_buildup(backingType: str) -> dict:
    """
    Initialize the buildup of a building element.

    This method creates a dictionary representing the layers of a building element, including their thickness and thermal conductivity.

    Returns:
        dict: A dictionary containing the buildup information.
    """
    if backingType == "SFS":
        return {
            "Plasterboard": {"thickness": 0.1, "conductivity": 0.04, "resistance": None},
            "Insulation": {"thickness": 0.2, "conductivity": 0.03, "resistance": None},
            "SFS_web": {"thickness": 0.05, "conductivity": 50.0, "resistance": None},
            "SFS_insul": {"thickness": 0.05, "conductivity": 50.0, "resistance": None}
        }
    else:
        return None
    

def calcR_se(claddingType: str) -> float:
    """
    Calculate the external surface thermal resistance.

    This method returns a standard value for the external surface thermal resistance, which is typically used in U-value calculations.

    Returns:
        float: The external surface thermal resistance in m²K/W.
    """
    if claddingType == "Ventilated Rainscreen":
        return 0.13
    elif claddingType == "Brick":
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

def calcR(thickness: float, conductivity: float, factor: float = 1.0) -> float:
    """
    Calculate the thermal resistance of a building element.

    Thermal resistance (R-value) is the measure of a material's ability to resist heat flow. 
    A higher R-value indicates better insulating properties.

    Returns:
        float: The calculated thermal resistance in m²K/W.
    """
    if conductivity != 0 and thickness !=0:
        return factor * thickness / (conductivity)
    else:
        return None

def calcR_centre(layers: list, backingType: str, R_T: float, R_si: float = 0.13, R_se: float = 0.13) -> float:
    """
    Calculate the thermal resistance of a buildup.

    This method sums the thermal resistances of each layer in a buildup.

    Returns:
        float: The calculated thermal resistance of the buildup in m²K/W.
    """
    if backingType != "SFS":
        R_centre: float = R_T + R_si + R_se
    else:
        R_centre: float = calcR_centre_SFS(layers)
    return R_centre

def calcR_T(resistances: list) -> float:
    return sum(resistances)

def calcR_centre_SFS(buildup: dict, R_T: float, insulationDepthStuds: float, flangeWidth: float, studDepth: float) -> float:
    """
    Calculate the corrected thermal resistance of a buildup.

    This method applies corrections based upon the type of wall that may affect the overall thermal resistance.

    Returns:
        float: The calculated corrected thermal resistance in m²K/W.
    """
    # Lookups:
    R_internalcavity: float = buildup["air_cavity"]["resistance"]
    R_a: float = R_T - buildup["SFS_web"]["resistance"]
    R_b: float = R_T - buildup["SFS_insul"]["resistance"]
    Fac_a: float = buildup["SFS_web"]["factor"]
    Fac_b: float = buildup["SFS_insul"]["factor"]

    R_max: float = R_a + R_b
    h_5: float = Fac_a/R_a + Fac_b/R_b
    R_5: float = 1/h_5
    R_min: float = R_5 + R_T - R_internalcavity
    p = calcp(insulationDepthStuds, flangeWidth, studDepth, R_min, R_max)
    R_T_SFS: float = p*R_max+(1-p)*R_min
    return R_T_SFS

def calcp(insulationDepthStuds: float, flangeWidth: float, studDepth: float, R_min: float, R_max:float) -> float:
    """
    Calculate the influence factor.

    Returns:
        float: The calculated correction factor.
    """
    if insulationDepthStuds == 0.0:
        p: float = 0.5
    else:
        if flangeWidth <= 50e-3:
            p: float = 0.8*(R_min/R_max)+0.32-0.2*(600/flangeWidth)-0.04*(studDepth/100)
        else:
            p: float = 0.8*(R_min/R_max)+0.24-0.2*(600/flangeWidth)-0.04*(studDepth/100)
    return p

def calcdeltaU_f(A_f:float, lambda_f:float, n_f:float, d1:float, R_1:float, R_tot:float, ) -> float:
    """
    Calculates the thermal losses from the fixings
    """
    return 0.8*((lambda_f*A_f*n_f)/d1)*((R_1/R_tot)**2)

def calcdeltaU_b(spacing_bracket_slab_vert: float,  spacing_bracket_slab_hor: float) -> float:
    """
    Calculates the thermal losses from the brackets at the slab.
    
    :return: Description
    :rtype: float
    """

    Chi_b: float = calcChi_b()
    freq_bracket: float = calcfreq_bracket( spacing_bracket_slab_vert,  spacing_bracket_slab_hor)
    return Chi_b * freq_bracket

def calcfreq_bracket( spacing_bracket_slab_vert: float,  spacing_bracket_slab_hor: float) -> float:
    if spacing_bracket_slab_vert != 0 and spacing_bracket_slab_hor != 0:
        return 1/(spacing_bracket_slab_vert*spacing_bracket_slab_hor)
    else:
        return None

def calcdeltaU_s(L_slab: float, ThermalBridge_slab: float,  h_wall: float) -> float:
    """
    Calculates the thermal losses from the shelf angle at the slab.
    """
    return (ThermalBridge_slab*L_slab)/(L_slab*(h_wall/1000))

def calcChi_b() -> float:
    """
    Calculates the Chi factor for the brackets. 
    """
    return 0.054  ###########Must create a function from the spreadsheet


def calcdeltaU_slab(deltaU_s: float, deltaU_b: float) -> float: ## Only input the slab brackets

    return deltaU_s + deltaU_b


def calcU_centre(U_buildup: float, deltaU_f: float, deltaU_b: float, deltaU_s:float) -> float:
    """
    Calculates the Centre wall U_value.
    
    :return: Description
    :rtype: float
    """
    return U_buildup + deltaU_f + deltaU_b + deltaU_s

def calcU_total(U_centre: float, deltaU_slab: float) -> float:
    """
    Calculates the final, total U_value.
    """
    return U_centre + deltaU_slab