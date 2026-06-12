"""Shared limits and GA defaults for the facade configurator."""

# Feasibility limits — designs exceeding these are penalised by the GA and
# flagged infeasible by the single-design calculator.
LIMIT_U_TOTAL = 0.2    # W/m²K  — max allowable U-value
LIMIT_I_UTIL = 0.9     # ratio  — structural failure above 1.0
LIMIT_EC = 300.0       # kgCO2e/m² — max allowable embodied carbon

# GA defaults (overridable per run via FacadeConfig.ga)
POP_SIZE = 152
N_GEN = 2000
CXPB = 1.0    # crossover probability
MUTPB = 0.1   # mutation probability
TOURN_SIZE = 2
ETA_CX = 5    # SBX crossover distribution index (lowered from 20 for more exploration)
ETA_MUT = 5   # Polynomial mutation distribution index (lowered from 20 for more exploration)
SEED = 42

# Sentinel fitness for infeasible designs (DEAP maximises, so very negative)
PENALTY = -1e6
