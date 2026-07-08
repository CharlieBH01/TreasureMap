"""Stick-system curtain-wall member structural check.

Replicates "Copy of Mullion structural check_BHFE v1.xlsx": a member under wind
UDL over its tributary width, checked for both deflection (required inertia vs
provided Ix) and bending stress (required modulus vs provided Zx). The governing
utilisation = max(deflection, stress) is returned as I_Util (≤ 1.0 passes — same
convention as the SFS check).

The beam primitives are generic over any member (Mullion or Transom) exposing
(section, span, trib_width, support_condition); only the mullion is wired into
I_Util for now.

All SI units (q in Pa, lengths m, E/σ in Pa, Ix m⁴, Zx m³).
"""
import os

import pandas as pd

from models.geometry import AluminiumProfile, RHS, Material, StickSystemCurtainWall
from models.structural.general import _ALU_DENSITY, _STEEL_DENSITY, _DATA_DIR, calcI_req

# Unit conversions to SI
_CM4_TO_M4 = 1e-8
_CM3_TO_M3 = 1e-6
_CM2_TO_M2 = 1e-4

# ULS partial load factor on wind for the stress (moment) check. The workbook
# checks deflection at the characteristic (unfactored) wind but bending stress
# at the factored wind (γQ·WL); see the "stress" sheet, cell U5.
GAMMA_Q = 1.5

# Material properties by construction type (Pa). Single source for E and
# allowable stress, mirroring how assembly.py hardcodes structural steel for the
# SFS. Densities live in models.structural.general.
_ALUMINIUM_E = 70e9
_ALUMINIUM_SIGMA = 140e6
_STEEL_S275_E = 205e9
_STEEL_S275_SIGMA = 275e6


def make_aluminium_material(co2: float = 0.0) -> Material:
    """Aluminium material for a proprietary curtain-wall profile."""
    return Material(name="Aluminium", E=_ALUMINIUM_E, allowable_stress=_ALUMINIUM_SIGMA,
                    density=_ALU_DENSITY, CO2=co2)


def make_steel_material(co2: float = 0.0) -> Material:
    """Grade S275 steel material for an add-on (RHS) member."""
    return Material(name="Steel S275", E=_STEEL_S275_E, allowable_stress=_STEEL_S275_SIGMA,
                    density=_STEEL_DENSITY, CO2=co2)


# ---------------------------------------------------------------------------
# Catalogues
# ---------------------------------------------------------------------------

_ALU_DF: "pd.DataFrame | None" = None
_RHS_DF: "pd.DataFrame | None" = None


def _load_aluminium_data() -> pd.DataFrame:
    global _ALU_DF
    if _ALU_DF is None:
        _ALU_DF = pd.read_csv(os.path.join(_DATA_DIR, "Mullion_aluminium_profiles.csv"))
    return _ALU_DF


def _load_addon_data() -> pd.DataFrame:
    global _RHS_DF
    if _RHS_DF is None:
        _RHS_DF = pd.read_csv(os.path.join(_DATA_DIR, "Mullion_addon_sections.csv"))
    return _RHS_DF


def lookupAluminiumProfile(row: int, material: Material) -> AluminiumProfile:
    """Aluminium profile by catalogue row, referencing the given material. Mass
    is computed from the cross-sectional area × the material's density (the
    catalogue has no mass column)."""
    d = _load_aluminium_data().loc[row]
    area_m2 = float(d["area_cm2"]) * _CM2_TO_M2
    return AluminiumProfile(
        ref=str(d["ref"]),
        depth=float(d["depth_mm"]) / 1000.0,
        Ix=float(d["Ix_cm4"]) * _CM4_TO_M4,
        Zx=float(d["Zx_cm3"]) * _CM3_TO_M3,
        mass_per_m=area_m2 * material.density,
        area=area_m2,
        material=material,
    )


def lookupRHS(row: int, material: Material) -> RHS:
    """Steel RHS/SHS add-on section by catalogue row, referencing the material."""
    d = _load_addon_data().loc[row]
    return RHS(
        ref=str(d["ref"]),
        depth=float(d["depth_mm"]) / 1000.0,
        Ix=float(d["Ix_cm4"]) * _CM4_TO_M4,
        Zx=float(d["Zx_cm3"]) * _CM3_TO_M3,
        mass_per_m=float(d["mass_kg_m"]),
        area=float(d["area_cm2"]) * _CM2_TO_M2,
        material=material,
    )


# ---------------------------------------------------------------------------
# Beam primitives (generic over a member; per support condition)
# ---------------------------------------------------------------------------

def calcLinearLoad_Member(member, windLoad: float) -> float:
    """Wind linear load on the member (N/m): w = q × tributary width."""
    return windLoad * member.trib_width


def calcDeflectionLimit_Member(span: float) -> float:
    """Allowable out-of-plane deflection (m), CWCT 3.5.2.2 banded by span:
    span < 3 m → L/200; < 7.5 m → L/300 + 5 mm; else → L/250."""
    if span < 3.0:
        return span / 200.0
    elif span < 7.5:
        return span / 300.0 + 0.005
    else:
        return span / 250.0


def calcIreq_Member(w: float, L: float, E: float, delta: float, support: str) -> float:
    """Required major-axis second moment of area (m⁴) under wind UDL, by support."""
    if support == "pinned_sliding":
        return calcI_req(w, delta, E, L)          # 5wL⁴/(384Eδ)
    elif support == "fixed_sliding":
        return w * L ** 4 / (185 * E * delta)
    elif support == "fixed_free":
        return w * L ** 4 / (8 * E * delta)       # cantilever
    elif support == "fixed_fixed":
        return w * L ** 4 / (384 * E * delta)
    raise ValueError(f"Unknown support condition '{support}'.")


def calcMoment_Member(w: float, L: float, support: str) -> float:
    """Maximum wind bending moment (N·m), by support condition."""
    if support in ("pinned_sliding", "fixed_sliding"):
        return w * L ** 2 / 8.0
    elif support == "fixed_free":
        return w * L ** 2 / 2.0                    # cantilever
    elif support == "fixed_fixed":
        return w * L ** 2 / 12.0
    raise ValueError(f"Unknown support condition '{support}'.")


def calcZreq_Member(moment: float, sigma_allow: float) -> float:
    """Required elastic section modulus (m³): Zx,req = M / σ_allow."""
    return moment / sigma_allow


# ---------------------------------------------------------------------------
# Forward analysis
# ---------------------------------------------------------------------------

def calcStructuralPerformance_Member(member, windLoad: float) -> dict:
    """Evaluate the deflection + stress checks for one member (Mullion/Transom).

    Returns a dict with keys: utilisation (= governing = max of the two),
    deflection_utilisation, stress_utilisation, deflection_limit_m, I_req_m4,
    I_provided_m4, Z_req_m3, Z_provided_m3, moment_Nm, linear_load_Npm,
    mass_per_m2_kg.
    """
    sec = member.section
    mat = sec.material
    w = calcLinearLoad_Member(member, windLoad)
    delta = calcDeflectionLimit_Member(member.span)
    # Deflection (SLS) at the characteristic wind; bending stress (ULS) at the
    # factored wind (γQ·WL).
    I_req = calcIreq_Member(w, member.span, mat.E, delta, member.support_condition)
    moment = GAMMA_Q * calcMoment_Member(w, member.span, member.support_condition)
    Z_req = calcZreq_Member(moment, mat.allowable_stress)

    deflection_util = I_req / sec.Ix
    stress_util = Z_req / sec.Zx
    return {
        "utilisation": max(deflection_util, stress_util),
        "deflection_utilisation": deflection_util,
        "stress_utilisation": stress_util,
        "deflection_limit_m": delta,
        "I_req_m4": I_req,
        "I_provided_m4": sec.Ix,
        "Z_req_m3": Z_req,
        "Z_provided_m3": sec.Zx,
        "moment_Nm": moment,
        "linear_load_Npm": w,
        "mass_per_m2_kg": sec.mass_per_m / member.trib_width,
    }


def calcStructuralPerformance_Mullion(scw: StickSystemCurtainWall, windLoad: float) -> dict:
    """Mullion structural performance for a curtain wall (reads scw.mullion)."""
    return calcStructuralPerformance_Member(scw.mullion, windLoad)


def calcUtilisation_Mullion(scw: StickSystemCurtainWall, windLoad: float) -> float:
    """Governing mullion utilisation (max of deflection and stress).
    ≤ 1.0 = PASS. Mirrors calcUtilisation_SFS's float return."""
    return calcStructuralPerformance_Mullion(scw, windLoad)["utilisation"]
