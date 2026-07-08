"""Shared limits and GA defaults for the facade configurator."""

# Feasibility limits — designs exceeding these are penalised by the GA and
# flagged infeasible by the single-design calculator.
LIMIT_U_TOTAL = 0.2    # W/m²K  — max allowable U-value
LIMIT_I_UTIL = 0.9     # ratio  — structural failure above 1.0
LIMIT_EC = 300.0       # kgCO2e/m² — max allowable embodied carbon

# GA defaults (overridable per run via FacadeConfig.ga)
POP_SIZE = 152
N_GEN = 2000

# Adaptive strategy: when the design space is fully enumerable (every ranged
# variable is discrete/int or a continuous param with a manufacturer's step) and
# no larger than this many designs, skip the GA and exhaustively evaluate every
# design — guaranteed-optimal and duplicate-free.
BRUTE_FORCE_MAX = 20000

# Auto-sizing of pop_size / n_gen from the space size, used only when the user
# did not pin them in FacadeConfig.ga.
AUTO_POP_MIN = 40
AUTO_POP_MAX = 200
AUTO_POP_PER_VAR = 8      # baseline pop scales with the number of variables
AUTO_GEN_MIN = 100
AUTO_GEN_MAX = 2000
AUTO_COVERAGE = 4         # target total evaluations ≈ COVERAGE × space (capped)
CXPB = 1.0    # crossover probability
MUTPB = 0.1   # mutation probability
TOURN_SIZE = 2
ETA_CX = 5    # SBX crossover distribution index (lowered from 20 for more exploration)
ETA_MUT = 5   # Polynomial mutation distribution index (lowered from 20 for more exploration)
SEED = 42

# Sentinel fitness for infeasible designs (DEAP maximises, so very negative)
PENALTY = -1e6

# Stick-system curtain wall: thermal (U-value) is not modelled yet, so a stick
# design reports a stub U_total and is never failed on the U gate. The mullion
# structural check (I_Util) and embodied carbon (EC) are the live metrics.
STICK_U_STUB = 0.0
LIMIT_U_TOTAL_STICK = 1e9

