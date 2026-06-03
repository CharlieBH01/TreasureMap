from models.Geometries2 import Buildup, SFS
import eurocodepy.ec3 as ec3

def calcDeflectionLimit_SFS(buildup: Buildup) -> float:
    if buildup.claddingType == "Brickwork" or buildup.claddingType == "Brickslip" or buildup.claddingType == "Ceramic Open Jointed Rainscreen" or buildup.claddingType == "Stone Open Jointed Rainscreen":
        return buildup.SFS.h_wall/500
    elif buildup.claddingType == "Ceramic Closed Jointed Rainscreen" or buildup.claddingType == "Stone Closed Jointed Rainscreen":
        return buildup.SFS.h_wall/500 # May need to extend this to span/720 or span/1000 for larger panels as the spreadsheet says
    elif buildup.claddingType == "" or buildup.claddingType == "" or buildup.claddingType == "" or buildup.claddingType == "":
        return buildup.SFS.h_wall/360
        
def calcDeflection_line_simple(load: float, I: float, E: float, length: float) -> float:
    """
    Calculate the deflection of a simply supported beam under uniformly distributed load

    Returns:
        float: deflection in m.
    """

    return 5*load*length**4/(384*E*I)

def calcI_req(load: float, maxdeflection: float, E: float, length: float) -> float:
    """
    Calculate the required stiffness in the major axis of a simply supported beam under uniformly distributed load

    Returns:
        float: required stiffness I_req in m^4.
    """

    return 5*load*length**4/(384*E*maxdeflection)


###Main interest here is to use the SFS dimensions and the required properties for them to find a section type which is best suited, and can then be used in the thermal calcs