def init_buildup(backingType: str) -> dict:
    """
    Initialize the buildup of a building element.

    This method creates a dictionary representing the layers of a building element, including their thickness and thermal conductivity.

    Returns:
        dict: A dictionary containing the buildup information.
    """
    if backingType == "SFS":
        buildup = {
            "Plasterboard": {"thickness": 0.1, "conductivity": 0.04, "resistance": None},
            "Insulation": {"thickness": 0.2, "conductivity": 0.03, "resistance": None},
            "SFS_web": {"thickness": 0.05, "conductivity": 50.0, "resistance": None},
            "SFS_insul": {"thickness": 0.05, "conductivity": 50.0, "resistance": None}
        }
    elif backingType == "Blockwork":
        buildup = {
            "1": {"description": "Plasterboard", "thickness": 0.1, "conductivity": 0.04, "resistance": None},
            "2": {"description": "Insulation", "thickness": 0.2, "conductivity": 0.03, "resistance": None},
            "3": {"description": "Blockwork", "thickness": 0.05, "conductivity": 0.02, "resistance": None}
        }
    return buildup

def calcR_se(claddingType: str) -> float:
    """
    Calculate the external surface thermal resistance.

    This method returns a standard value for the external surface thermal resistance, which is typically used in U-value calculations.

    Returns:
        float: The external surface thermal resistance in m²K/W.
    """
    if claddingType == "Ventilated Rainscreen":
        R_se:float = 0.13
    elif claddingType == "Brick":
        R_se:float = 0.04
    else:
        R_se:float = None
    return R_se

def calcR_si() -> float:
    """
    Calculate the internal surface thermal resistance.

    This method returns a standard value for the internal surface thermal resistance, which is typically used in U-value calculations.

    Returns:
        float: The internal surface thermal resistance in m²K/W.
    """
    return 0.13

def calcU_centre() -> float:
    """
    Calculate the U-value of a building element.

    The U-value is a measure of thermal transmittance, indicating how well a building element conducts heat. 
    A lower U-value indicates better insulation properties.

    Returns:
        float: The calculated U-value in W/m²K.
    """
    return 0.25

def calcR(thickness: float, conductivity: float, factor: float = 1.0) -> float:
    """
    Calculate the thermal resistance of a building element.

    Thermal resistance (R-value) is the measure of a material's ability to resist heat flow. 
    A higher R-value indicates better insulating properties.

    Returns:
        float: The calculated thermal resistance in m²K/W.
    """
    return factor * thickness / (conductivity)

def calcR_centre(backingType: str, buildup: dict, claddingType: str, R_si: float = 0.13, R_se: float = 0.13) -> float:
    """
    Calculate the thermal resistance of a buildup.

    This method sums the thermal resistances of each layer in a buildup.

    Returns:
        float: The calculated thermal resistance of the buildup in m²K/W.
    """
    if backingType != "SFS":
        R_centre: float = sum([calcR(layer["thickness"], layer["conductivity"]) for layer in buildup.values()]) + R_si + R_se
    else:
        R_centre: float = calcR_centre_SFS(buildup)

    return R_centre

def calcR_centre_SFS(buildup: dict) -> float:
    """
    Calculate the corrected thermal resistance of a buildup.

    This method applies corrections based upon the type of wall that may affect the overall thermal resistance.

    Returns:
        float: The calculated corrected thermal resistance in m²K/W.
    """
    R_a: float = sum([layer["resistance"] for layer in buildup.values()]) - buildup["SFS_web"]["resistance"]
    R_b: float = sum([layer["resistance"] for layer in buildup.values()]) - buildup["SFS_insul"]["resistance"]
    R_max: float = R_a+R_b
    h_5: float = buildup["SFS_web"]["factor"]/buildup["SFS_web"]["resistance"] + buildup["SFS_insul"]["factor"]/buildup["SFS_insul"]["resistance"]
    R_min: float = 
    return 0.5