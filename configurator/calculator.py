"""Single-design facade calculation (no optimisation).

Computes the three objectives plus the intermediate values the calcs write
onto the domain graph, for one fully-resolved set of parameter values.
"""
import models.structural as Structural
import models.sustainability as Sustainability
import RainscreenSFS

from configurator.assembly import build_facade
from configurator.constants import LIMIT_U_TOTAL, LIMIT_I_UTIL, LIMIT_EC


def calculate_characteristics(values: dict, targets: dict = None) -> dict:
    """Evaluate one fixed design. `values` must be a complete
    {param_key: scalar} dict (see configurator.parameters). `targets`
    optionally overrides the default feasibility limits."""
    if targets is None:
        targets = {}
    limit_u = targets.get("U_total", LIMIT_U_TOTAL)
    limit_i = targets.get("I_Util", LIMIT_I_UTIL)
    limit_ec = targets.get("EC", LIMIT_EC)
    facade, sfs, buildup = build_facade(values)

    # float() casts strip numpy scalar types (np.bool_ from comparisons is not
    # JSON serializable)
    EC = float(Sustainability.calcEC_Facade(facade))
    U_total = float(RainscreenSFS.U_total(facade=facade))  # writes intermediates onto facade
    structural = Structural.calcStructuralPerformance_SFS(sfs, buildup, windLoad=values["wind_load"])
    I_Util = float(structural["utilisation"])

    return {
        "objectives": {
            "U_total": U_total,        # W/m²K
            "I_Util": I_Util,          # ratio (<=1 passes)
            "EC": EC,                  # kgCO2e/m²
        },
        # Grouped by the objective they explain, so the UI can show each
        # objective's intermediates directly beneath its result
        "intermediate": {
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
        },
        "feasibility": {
            "U_total_ok": U_total <= limit_u,
            "I_Util_ok": I_Util <= limit_i,
            "EC_ok": EC <= limit_ec,
            "all_ok": U_total <= limit_u and I_Util <= limit_i and EC <= limit_ec,
            "limits": {"U_total": limit_u, "I_Util": limit_i, "EC": limit_ec},
        },
    }
