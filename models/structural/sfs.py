"""Rainscreen SFS structural check (deflection utilisation under wind)."""
import os

import pandas as pd

from models.geometry import BuildUp, Profile_C, SFS, Material
from models.structural.general import (
    _STEEL_DENSITY, _DATA_DIR, calcDeflection_line_simple, calcI_req,
)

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
    """Return the deflection divisor (360 or 500) for a given SFS cladding type.
    Source: SFS stud calculator_Template.xlsx, Guidance sheet."""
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
    """Deflection limit for an SFS wall based on cladding type (m).
    Limit = h_wall / divisor."""
    divisor = calcDeflectionDivisor_SFS(buildup.claddingType)
    return sfs.h_wall / divisor


# ---------------------------------------------------------------------------
# Load calculations
# ---------------------------------------------------------------------------

def calcLinearLoad_SFS(sfs: SFS, windLoad: float) -> float:
    """Linear (line) load on an SFS stud from wind pressure (N/m).
    Formula: w = q × s_loaded."""
    return windLoad * sfs.spacingLoaded


def calcI_req_SFS(sfs: SFS, buildup: BuildUp, windLoad: float) -> float:
    """Required major-axis second moment of area for an SFS stud (m⁴).
      1. deflection_limit = h_wall / divisor            (m)
      2. linear_load      = windLoad × spacingLoaded    (N/m)
      3. I_req            = 5wL⁴ / (384 × E × δ)        (m⁴)
    """
    deflection_limit = calcDeflectionLimit_SFS(sfs, buildup)          # m
    linear_load = calcLinearLoad_SFS(sfs, windLoad)                  # N/m
    return calcI_req(linear_load, deflection_limit, sfs.steel.E, sfs.h_wall)  # m⁴


# ---------------------------------------------------------------------------
# Section selection
# ---------------------------------------------------------------------------

_KINGSPAN_DF: "pd.DataFrame | None" = None


def _load_kingspan_data() -> pd.DataFrame:
    global _KINGSPAN_DF
    if _KINGSPAN_DF is None:
        csv_path = os.path.join(_DATA_DIR, "Kingspan_C_sections.csv")
        _KINGSPAN_DF = pd.read_csv(csv_path)
    return _KINGSPAN_DF


def initiateData(sectionData: pd.Series, steel: Material) -> Profile_C:
    area_m2 = sectionData["Area (mm²)"] * 1e-6          # mm² → m²
    if steel.density is None:
        mass_per_m = area_m2 * _STEEL_DENSITY           # kg/m  (area × density)
    else:
        mass_per_m = area_m2 * steel.density
    I_y = sectionData["Ixx Effective (cm⁴)"] * 1e-8  # cm⁴ → m⁴
    return Profile_C(
        depth=sectionData["W (mm)"] / 1000,
        gauge=sectionData["T (mm)"] / 1000,
        flangeWidth=sectionData["F (mm)"] / 1000,
        mass_per_m=mass_per_m,
        I_y=I_y,
    )


def lookupSectionRow(section_row: int, steel: Material) -> Profile_C:
    """Look up a Kingspan C-stud by catalogue row index and return a fully
    populated Profile_C ready for structural analysis."""
    df = _load_kingspan_data()
    sectionData = df.loc[section_row]
    return initiateData(sectionData, steel)


def lookupSectionName(section_ref: str, steel: Material) -> Profile_C:
    """Look up a Kingspan C-stud by section reference (e.g. 'C150070160')."""
    df = _load_kingspan_data()
    sectionData = df[df["Section Ref."] == section_ref]
    return initiateData(sectionData, steel)


# ---------------------------------------------------------------------------
# Forward analysis (profile-first: given a section, evaluate performance)
# ---------------------------------------------------------------------------

def calcDeflection_SFS(sfs: SFS, buildup: BuildUp, windLoad: float) -> float:
    """Actual mid-span deflection of an SFS stud under wind load (m)."""
    if sfs.sectionVert.I_y is None:
        raise ValueError(
            "sfs.sectionVert.I_y is not set. "
            "Populate Profile_C via lookupSection() before calling calcDeflection_SFS()."
        )
    linear_load = calcLinearLoad_SFS(sfs, windLoad)
    return calcDeflection_line_simple(linear_load, sfs.sectionVert.I_y, sfs.steel.E, sfs.h_wall)


def calcUtilisation_SFS(sfs: SFS, buildup: BuildUp, windLoad: float) -> float:
    """Deflection utilisation ratio: actual deflection / deflection limit.
    A value ≤ 1.0 means the section passes the deflection check."""
    deflection = calcDeflection_SFS(sfs, buildup, windLoad)
    deflection_limit = calcDeflectionLimit_SFS(sfs, buildup)
    return deflection / deflection_limit


def calcStructuralPerformance_SFS(sfs: SFS, buildup: BuildUp, windLoad: float) -> dict:
    """Evaluate all structural performance metrics for an SFS wall in one call.

    Returns a dict with keys: deflection_limit_m, deflection_m, utilisation,
    I_provided_m4, I_req_m4, mass_per_m2_kg.
    """
    deflection_limit = calcDeflectionLimit_SFS(sfs, buildup)
    deflection = calcDeflection_SFS(sfs, buildup, windLoad)
    I_req = calcI_req_SFS(sfs, buildup, windLoad)
    mass_per_m2 = calcMassPerM2_SFS(sfs, sfs.sectionVert.mass_per_m)

    return {
        "deflection_limit_m": deflection_limit,
        "deflection_m": deflection,
        "utilisation": deflection / deflection_limit,
        "I_provided_m4": sfs.sectionVert.I_y,
        "I_req_m4": I_req,
        "mass_per_m2_kg": mass_per_m2,
    }


# ---------------------------------------------------------------------------
# Embodied carbon / mass
# ---------------------------------------------------------------------------

def calcMassPerM2_SFS(sfs: SFS, mass_per_m_kg: float) -> float:
    """Steel mass of SFS studs per m² of wall area (kg/m²).
    Formula: (1 / spacingHor) × h_wall × mass_per_m."""
    return (1 / sfs.spacingHor) * sfs.h_wall * mass_per_m_kg
