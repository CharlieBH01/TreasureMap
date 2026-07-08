"""Single-design facade calculation (no optimisation).

Computes the three objectives plus the intermediate values the calcs write
onto the domain graph, for one fully-resolved set of parameter values.
"""
import models.structural as Structural
import models.sustainability as Sustainability
import RainscreenSFS

from configurator.assembly import build_facade
from configurator import constants as C
from configurator.constants import LIMIT_U_TOTAL, LIMIT_I_UTIL, LIMIT_EC


def calculate_characteristics(values: dict, targets: dict = None) -> dict:
    """Evaluate one fixed design. `values` must be a complete
    {param_key: scalar} dict (see configurator.parameters). `targets`
    optionally overrides the default feasibility limits."""
    if targets is None:
        targets = {}
    limit_i = targets.get("I_Util", LIMIT_I_UTIL)
    limit_ec = targets.get("EC", LIMIT_EC)
    facade, system, buildup = build_facade(values)

    if values.get("facade_type", "rainscreen") == "stick":
        objectives, intermediate = _evaluate_stick(facade, system, values)
        # Thermal not modelled yet: stub U_total and never fail the U gate.
        limit_u = C.LIMIT_U_TOTAL_STICK
    else:
        objectives, intermediate = _evaluate_rainscreen(facade, system, buildup, values)
        limit_u = targets.get("U_total", LIMIT_U_TOTAL)

    U_total = objectives["U_total"]
    I_Util = objectives["I_Util"]
    EC = objectives["EC"]
    return {
        "objectives": objectives,
        "intermediate": intermediate,
        "feasibility": {
            "U_total_ok": U_total <= limit_u,
            "I_Util_ok": I_Util <= limit_i,
            "EC_ok": EC <= limit_ec,
            "all_ok": U_total <= limit_u and I_Util <= limit_i and EC <= limit_ec,
            "limits": {"U_total": limit_u, "I_Util": limit_i, "EC": limit_ec},
        },
    }


def _evaluate_rainscreen(facade, sfs, buildup, values: dict):
    # float() casts strip numpy scalar types (np.bool_ from comparisons is not
    # JSON serializable)
    EC = float(Sustainability.calcEC_Facade(facade))
    U_total = float(RainscreenSFS.U_total(facade=facade))  # writes intermediates onto facade
    structural = Structural.calcStructuralPerformance_SFS(sfs, buildup, windLoad=values["wind_load"])
    objectives = {
        "U_total": U_total,        # W/m²K
        "I_Util": float(structural["utilisation"]),  # ratio (<=1 passes)
        "EC": EC,                  # kgCO2e/m²
    }
    # Grouped by the objective they explain, so the UI can show each objective's
    # intermediates directly beneath its result
    intermediate = {
        "thermal": {
            "R_T": float(buildup.R_T),
            "R_centre": float(buildup.R_centre),
            "U_centre_wall": float(buildup.U_centre),
            "U_centre_facade": float(facade.U_centre),
            "deltaU_slab": float(facade.slab.deltaU),
            "deltaU_fixings": float(facade.fixingArrangement.deltaU),
            "deltaU_brackets": float(facade.bracketArrangement.deltaU),
        },
        "structural": {
            "deflection_m": float(structural["deflection_m"]),
            "deflection_limit_m": float(structural["deflection_limit_m"]),
            "I_provided_m4": float(structural["I_provided_m4"]),
            "I_req_m4": float(structural["I_req_m4"]),
        },
        "carbon": {
            "steel_mass_per_m2_kg": float(structural["mass_per_m2_kg"]),
        },
    }
    return objectives, intermediate


def _evaluate_stick(facade, cw, values: dict):
    EC = float(Sustainability.calcEC_Facade(facade))
    structural = Structural.calcStructuralPerformance_Mullion(cw, windLoad=values["wind_load"])
    objectives = {
        "U_total": C.STICK_U_STUB,   # thermal not modelled yet
        "I_Util": float(structural["utilisation"]),  # governing mullion utilisation
        "EC": EC,                    # kgCO2e/m²
    }
    intermediate = {
        # No thermal group yet for stick walls.
        "structural": {
            "deflection_limit_m": float(structural["deflection_limit_m"]),
            "deflection_utilisation": float(structural["deflection_utilisation"]),
            "stress_utilisation": float(structural["stress_utilisation"]),
            "I_provided_m4": float(structural["I_provided_m4"]),
            "I_req_m4": float(structural["I_req_m4"]),
            "Z_provided_m3": float(structural["Z_provided_m3"]),
            "Z_req_m3": float(structural["Z_req_m3"]),
            "moment_Nm": float(structural["moment_Nm"]),
        },
        "carbon": {
            "mullion_mass_per_m2_kg": float(structural["mass_per_m2_kg"]),
        },
    }
    return objectives, intermediate
