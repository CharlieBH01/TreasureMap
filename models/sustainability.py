from models.Geometries2 import Material, Layer, BuildUp, SFS, Facade
import models.ThermalCalcs as Thermal

def calcEC_SFS(sfs: SFS) -> float:
    """
    Calculate the A1-3 embodied carbon of a steel frame structure.
    One bay is considered as the height of the wall and 1 metre width.

    Returns:
        float: The total embodied carbon in kg CO2e/m2.
    """
    # Example quantities (these should be calculated based on the design)
    massSteel = sfs.sectionVert.mass_per_m * sfs.h_sfs / sfs.spacingHor + sfs.sectionVert.mass_per_m * sfs.n_studs_hor # kg
    embodied_carbon_steel = massSteel * sfs.steel.CO2

    if sfs.insulation is not None and sfs.insulation.thickness != 0 and sfs.insulation.material.density is not None:
        massInsulation = sfs.insulation.thickness * sfs.insulation.material.density
        embodied_carbon_insulation = massInsulation * sfs.insulation.material.CO2
    else:
        massInsulation = 0  # kg
        embodied_carbon_insulation = 0  # kg CO2e

    return embodied_carbon_steel + embodied_carbon_insulation

def calcEC_Buildup(buildup: BuildUp) -> float:
    """
    Calculate the A1-3 embodied carbon of a wall buildup per unit area. 

    Returns:
        float: The total embodied carbon in kg CO2e/m2.
    """
    # Example quantities (these should be calculated based on the design)
    embodied_carbon = 0
    for layer in buildup.layers:
        if layer.material.density is not None and layer.thickness != 0 and layer.material.CO2 is not None:
            mass_layer = layer.thickness * layer.material.density
            embodied_carbon += mass_layer * layer.material.CO2
    return embodied_carbon

def calcEC_Facade(facade) -> float:
    """
    Calculate the total A1-3 embodied carbon of the facade per unit area. 

    Returns:
        float: The total embodied carbon in kg CO2e/m2.
    """

    EC = 0
    EC += calcEC_Buildup(facade.buildup)
    if facade.buildup.sfs is not None:
        EC += calcEC_SFS(facade.buildup.sfs)
    return EC