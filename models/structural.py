from models.Geometries2 import BuildUp, Profile_C, SFS, Material
import pandas as pd
import os

_STEEL_DENSITY = 7850.0  # kg/m³ — default density for structural steel

# All functions use SI base units throughout:
#   length        → m
#   force         → N
#   pressure      → Pa  (N/m²)
#   linear load   → N/m
#   stress        → Pa  (N/m²)
#   second moment → m⁴
#   mass          → kg

# ---------------------------------------------------------------------------
# Deflection limits
# ---------------------------------------------------------------------------

# Cladding types that require span/500 deflection limit
_CLADDING_500 = {
    "Brickwork",
    "Brickslip",
    "Ceramic Open Jointed Rainscreen",
    "Stone Open Jointed Rainscreen",
    "Ceramic Closed Jointed Rainscreen",
    "Stone Closed Jointed Rainscreen",
    "Open Jointed Rainscreen Large Brittle Panels",
}

# Cladding types that require span/360 deflection limit
_CLADDING_360 = {
    "Metal Rainscreen",
    "Open Jointed Rainscreen Small Panels",
    "Sandwich Panel",
    "Overlapping Shingle",
    "Tiles",
    "Standing Seam",
    "Other",
}


def calcDeflectionDivisor_SFS(cladding_type: str) -> int:
    """
    Return the deflection divisor (360 or 500) for a given SFS cladding type.
    Source: SFS stud calculator_Template.xlsx, Guidance sheet.
    """
    if cladding_type in _CLADDING_500:
        return 500
    elif cladding_type in _CLADDING_360:
        return 360
    else:
        raise ValueError(
            f"Unknown cladding type '{cladding_type}'. "
            f"Expected one of: {sorted(_CLADDING_500 | _CLADDING_360)}"
        )


def calcDeflectionLimit_SFS(sfs: SFS, buildup: BuildUp) -> float:
    """
    Deflection limit for an SFS wall based on cladding type (m).

    Limit = h_wall / divisor

    Parameters:
        sfs: SFS instance — provides h_wall (m).
        buildup: BuildUp instance — provides claddingType for the divisor.

    Returns:
        Deflection limit in metres.

    Source: SFS stud calculator_Template.xlsx, Guidance sheet.
    """
    divisor = calcDeflectionDivisor_SFS(buildup.claddingType)
    return sfs.h_wall / divisor


# ---------------------------------------------------------------------------
# Load calculations
# ---------------------------------------------------------------------------

def calcLinearLoad_SFS(sfs: SFS, windLoad: float) -> float:
    """
    Linear (line) load on an SFS stud from wind pressure (N/m).

    Uses sfs.spacingLoaded — the spacing of studs that actually receive
    cladding brackets. For brickwork this equals spacingHor; for rainscreens
    with intermediate studs it may be larger than spacingHor.

    Parameters:
        sfs: SFS instance.
        windLoad: Design wind pressure (Pa = N/m²).

    Returns:
        Linear load in N/m.

    Formula: w = q × s_loaded
    Source: SFS stud calculator_Template.xlsx, 'SFS calculator' sheet, cell F22.
    """
    return windLoad * sfs.spacingLoaded


# ---------------------------------------------------------------------------
# Stiffness / deflection calculations (generic SI primitives)
# ---------------------------------------------------------------------------

def calcDeflection_line_simple(load: float, I: float, E: float, length: float) -> float:
    """
    Mid-span deflection of a simply supported beam under uniformly distributed load.

    All parameters in consistent SI units:
        load   → N/m
        I      → m⁴
        E      → Pa
        length → m

    Returns:
        Deflection in metres.
    """
    return 5 * load * length**4 / (384 * E * I)

def calcI_req(load: float, maxdeflection: float, E: float, length: float) -> float:
    """
    Required major-axis second moment of area for a simply supported beam
    under UDL not to exceed a deflection limit.

    All parameters in consistent SI units:
        load          → N/m
        maxdeflection → m
        E             → Pa
        length        → m

    Returns:
        Required I in m⁴.
    """
    return 5 * load * length**4 / (384 * E * maxdeflection)

def calcI_req_SFS(sfs: SFS, buildup: BuildUp, windLoad: float) -> float:
    """
    Required major-axis second moment of area for an SFS stud (m⁴).

    Replicates the SFS calculator spreadsheet sequence:
      1. deflection_limit = h_wall / divisor            (m)
      2. linear_load      = windLoad × spacingLoaded    (N/m)
      3. I_req            = 5wL⁴ / (384 × E × δ)       (m⁴)

    Young's modulus E is taken from sfs.steel.E (Pa).

    Parameters:
        sfs: SFS instance — provides h_wall, spacingLoaded, steel.E.
        buildup: BuildUp instance — provides claddingType for deflection divisor.
        windLoad: Design wind pressure (Pa = N/m²).

    Returns:
        Required Ixx in m⁴.

    Source: SFS stud calculator_Template.xlsx, cells F21–F23.
    """
    deflection_limit = calcDeflectionLimit_SFS(sfs, buildup)          # m
    linear_load      = calcLinearLoad_SFS(sfs, windLoad)          # N/m
    return calcI_req(linear_load, deflection_limit, sfs.steel.E, sfs.h_wall)  # m⁴


# ---------------------------------------------------------------------------
# Section selection
# ---------------------------------------------------------------------------

_KINGSPAN_DF: "pd.DataFrame | None" = None

def _load_kingspan_data() -> pd.DataFrame:
    global _KINGSPAN_DF
    if _KINGSPAN_DF is None:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        csv_path = os.path.join(base, "data", "Kingspan_C_sections.csv")
        _KINGSPAN_DF = pd.read_csv(csv_path)
    return _KINGSPAN_DF


# ---------------------------------------------------------------------------
# Section lookup (profile-first / GA direction)
# ---------------------------------------------------------------------------

def initiateData(sectionData: pd.Series, steel: Material) -> Profile_C:
    area_m2 = sectionData["Area (mm²)"] * 1e-6          # mm² → m²
    if steel.density is None:
        mass_per_m = area_m2 * 7850                     # kg/m  (area × density)
    else:
        mass_per_m = area_m2 * steel.density
    I_y = sectionData["Ixx Effective (cm⁴)"] * 1e-8  # cm⁴ → m⁴
    return Profile_C(
        depth = sectionData["W (mm)"] / 1000,
        gauge = sectionData["T (mm)"] / 1000,
        flangeWidth= sectionData["F (mm)"] / 1000,
        mass_per_m = mass_per_m,
        I_y = I_y,
    )

def lookupSectionRow(section_row: int, steel: Material) -> Profile_C:
    """
    Look up a Kingspan C-stud by section reference and return a fully populated
    Profile_C ready for structural analysis.

    mass_per_m is calculated from the catalogue cross-sectional area and the
    supplied steel density (not read from the catalogue's mass column), so the
    GA can explore non-standard densities if needed.

    Parameters:
        section_row: Index of the row in the Kingspan catalogue.
        steel: Material instance with steel properties.

    Returns:
        Profile_C with depth, gauge, flangeWidth, I_y (m⁴), and mass_per_m (kg/m).

    Raises:
        ValueError if section_row is not in the catalogue.
    """
    df = _load_kingspan_data()
    sectionData = df.loc[section_row]
    
    return initiateData(sectionData, steel)

def lookupSectionName(section_ref: str, steel: Material) -> Profile_C:
    """
    Look up a Kingspan C-stud by section reference and return a fully populated
    Profile_C ready for structural analysis.

    mass_per_m is calculated from the catalogue cross-sectional area and the
    supplied steel density (not read from the catalogue's mass column), so the
    GA can explore non-standard densities if needed.

    Parameters:
        section_ref: Kingspan section reference, e.g. 'C150070160'.
        steel: Material instance with steel properties.

    Returns:
        Profile_C with depth, gauge, flangeWidth, I_y (m⁴), and mass_per_m (kg/m).

    Raises:
        ValueError if section_ref is not in the catalogue.
    """
    df = _load_kingspan_data()
    sectionData = df[df["Section Ref."] == section_ref]
    
    return initiateData(sectionData, steel)

# ---------------------------------------------------------------------------
# Forward analysis (profile-first: given a section, evaluate performance)
# ---------------------------------------------------------------------------

def calcDeflection_SFS(sfs: SFS, buildup: BuildUp, windLoad: float) -> float:
    """
    Actual mid-span deflection of an SFS stud under wind load (m).

    Uses the section's effective moment of inertia (sfs.sectionVert.I_y, m⁴)
    and the steel Young's modulus (sfs.steel.E, Pa).

    Parameters:
        sfs: SFS instance — sectionVert.I_y must be set (via lookupSection).
        buildup: BuildUp instance — provides claddingType (for context).
        windLoad: Design wind pressure (Pa = N/m²).

    Returns:
        Mid-span deflection in metres.
    """
    if sfs.sectionVert.I_y is None:
        raise ValueError(
            "sfs.sectionVert.I_y is not set. "
            "Populate Profile_C via lookupSection() before calling calcDeflection_SFS()."
        )
    linear_load = calcLinearLoad_SFS(sfs, windLoad)

    return calcDeflection_line_simple(linear_load, sfs.sectionVert.I_y, sfs.steel.E, sfs.h_wall)


def calcUtilisation_SFS(sfs: SFS, buildup: BuildUp, windLoad: float) -> float:
    """
    Deflection utilisation ratio: actual deflection / deflection limit.

    A value ≤ 1.0 means the section passes the deflection check.

    Parameters:
        sfs: SFS instance.
        buildup: BuildUp instance.
        windLoad: Design wind pressure (Pa = N/m²).

    Returns:
        Utilisation ratio (dimensionless). ≤ 1.0 = PASS.
    """
    deflection       = calcDeflection_SFS(sfs, buildup, windLoad)
    deflection_limit = calcDeflectionLimit_SFS(sfs, buildup)
    return deflection / deflection_limit


def calcStructuralPerformance_SFS(sfs: SFS, buildup: BuildUp, windLoad: float) -> dict:
    """
    Evaluate all structural performance metrics for an SFS wall in one call.

    Intended as the GA fitness evaluation entry point for structural outputs.
    The section must already be defined (sfs.sectionVert populated via lookupSection).

    Parameters:
        sfs: SFS instance.
        buildup: BuildUp instance.
        windLoad: Design wind pressure (Pa = N/m²).

    Returns:
        Dict with keys:
            deflection_limit_m  — allowable deflection (m)
            deflection_m        — actual deflection under wind load (m)
            utilisation         — deflection / limit  (≤ 1.0 = PASS)
            I_provided_m4       — effective Ixx of the chosen section (m⁴)
            I_req_m4            — minimum Ixx needed to just pass (m⁴)
            mass_per_m2_kg      — steel stud mass per m² of wall (kg/m²)
    """
    deflection_limit = calcDeflectionLimit_SFS(sfs, buildup)
    deflection       = calcDeflection_SFS(sfs, buildup, windLoad)
    I_req            = calcI_req_SFS(sfs, buildup, windLoad)
    mass_per_m2      = calcMassPerM2_SFS(sfs, sfs.sectionVert.mass_per_m)

    return {
        "deflection_limit_m" : deflection_limit,
        "deflection_m"       : deflection,
        "utilisation"        : deflection / deflection_limit,
        "I_provided_m4"      : sfs.sectionVert.I_y,
        "I_req_m4"           : I_req,
        "mass_per_m2_kg"     : mass_per_m2,
    }


# ---------------------------------------------------------------------------
# Embodied carbon / mass
# ---------------------------------------------------------------------------

def calcMassPerM2_SFS(sfs: SFS, mass_per_m_kg: float) -> float:
    """
    Steel mass of SFS studs per m² of wall area (kg/m²).

    Uses sfs.spacingHor (overall stud spacing including intermediates) for
    mass accounting, and sfs.h_wall for the span.

    Parameters:
        sfs: SFS instance.
        mass_per_m_kg: Linear mass of the selected stud section (kg/m).

    Returns:
        Mass in kg/m².

    Formula: (1 / spacingHor) × h_wall × mass_per_m
    Source: SFS stud calculator_Template.xlsx, 'EXAMPLES' sheet, column L/O.
    """
    return (1 / sfs.spacingHor) * sfs.h_wall * mass_per_m_kg


# Main interest: use SFS geometry + selected section for thermal calcs downstream
