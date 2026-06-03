from deap import base, creator, tools, algorithms
import models.ThermalCalcs as Thermal
import models.Geometries2 as Geo
import RainscreenSFS
import random
import math

# ==========
# CONFIG
# ==========
random.seed(42)  # for reproducibility
N_VARS = 10  # number of design variables (e.g., panel dimensions, spacings, material indices)
POP_SIZE = 152
N_GEN = 1000
CXPB = 0.9   # crossover probability
MUTPB = 0.15  # mutation probability
TOURN_SIZE = 2
ETA_CX = 20  # SBX crossover distribution index
ETA_MUT = 20 # Polynomial mutation distribution index

# Variable bounds (min,max) per variable — replace with your real bounds
BOUNDS = [
    (0.10,0.20),#studDepth = 0.15
    (0.001,0.01),#studGauge = 0.0015
    (0.03,0.05),#flangeWidth = 0.04
    (0,0.15),#insulationDepth = 0.150
    (1,6),#n_studs_hor = 3
    (0.1,0.6),#studSpacingHor=0.45
    (0.5,0.7),#fixingSpacing_Hor = 0.6
    (0.5,0.7),#fixingSpacing_Vert = 0.6
    (0.65,0.85),#rainscreen_bracket_spacing_vert=0.750
    (0.5,0.7)#rainscreen_bracket_spacing_hor=0.600
]

# ==========
# PLACEHOLDERS you will implement
# ==========

def evaluate(ind):
    """
    Compute ALL objectives for a given individual.
    Return a tuple of floats
    
    """
    layer0thickness = 0.3
    layer1thickness = 0.0125
    layer2thickness = 0.05
    layer3thickness = 0.015
    studDepth = ind[0]
    studGauge = ind[1]
    flangeWidth = ind[2]
    insulationDepth = ind[3]
    h_wall = 3.5
    n_studs_hor = ind[4]
    studSpacingHor=ind[5]
    claddingType: str = "Ceramic Open Jointed Rainscreen"
    backingType: str = "SFS"
    L_slab=1.0
    ThermalBridge=0.026
    fixingConductivity=17.0
    fixingDiameter=0.005
    fixingSpacing_Hor = ind[6]
    fixingSpacing_Vert = ind[7]
    rainscreenBracketChi_b = 0.028
    rainscreen_bracket_spacing_vert=ind[8]
    rainscreen_bracket_spacing_hor=ind[9]

    U_total = RainscreenSFS.U_total(layer0thickness, layer1thickness, layer2thickness, layer3thickness, studDepth, studGauge, flangeWidth, insulationDepth, h_wall, n_studs_hor, studSpacingHor, claddingType, backingType, L_slab, ThermalBridge, fixingConductivity, fixingDiameter, fixingSpacing_Hor, fixingSpacing_Vert, rainscreenBracketChi_b, rainscreen_bracket_spacing_vert, rainscreen_bracket_spacing_hor)

    # make it negative for minimisation:
    obj1 = -U_total

    return (obj1,) #Ensure comma at the end for tuple (even if single objective)

def is_feasible(ind):
    """
    Return True/False to indicate constraint satisfaction
    """
    return True  #Always returning true (Placeholder)

def repair(ind):
    """
    Enforce feasibility by projection or correction.
    Called after crossover/mutation and before evaluation.
    """
    for i, (lo, hi) in enumerate(BOUNDS):
        ind[i] = min(max(ind[i], lo), hi)
    return ind


# ==========
# DEAP setup
# ==========

# Multi-objective: The weights correspond to the objectives, set negative for minimisation
creator.create("FitnessObjective", base.Fitness, weights=(1.0,))
creator.create("Individual", list, fitness=creator.FitnessObjective)

toolbox = base.Toolbox()

# Initialise variables uniformly within bounds
def init_var(i):
    lo, hi = BOUNDS[i]
    return random.uniform(lo, hi)

def init_ind():
    return creator.Individual([init_var(i) for i in range(N_VARS)])

toolbox.register("individual", init_ind)
toolbox.register("population", tools.initRepeat, list, toolbox.individual)

# Operators
toolbox.register("mate", tools.cxSimulatedBinaryBounded,
                low=[b[0] for b in BOUNDS],
                up=[b[1] for b in BOUNDS],
                eta=ETA_CX)

toolbox.register("mutate", tools.mutPolynomialBounded,
                low=[b[0] for b in BOUNDS],
                up=[b[1] for b in BOUNDS],
                eta=ETA_MUT,
                indpb=1.0 / N_VARS)

toolbox.register("select", tools.selNSGA2)

# Evaluation with feasibility handling
def evaluate_with_constraints(ind):
    ind = repair(ind)
    if not is_feasible(ind):
        # Penalise infeasible solutions strongly
        # You can pick any large penalty; keep consistent scaling
        PENALTY = 1e6
        # Match the number of objectives
        return (PENALTY,PENALTY,)
    return evaluate(ind)

toolbox.register("evaluate", evaluate_with_constraints)

# ==========
# MAIN LOOP
# ==========

def run():
    # Initial population
    pop = toolbox.population(n=POP_SIZE)

    # Evaluate initial population
    fitnesses = list(map(toolbox.evaluate, pop))
    for ind, fit in zip(pop, fitnesses):
        ind.fitness.values = fit

    # The crowding-distance sorting must be applied before the main loop
    pop = toolbox.select(pop, len(pop))

    for gen in range(1, N_GEN + 1):
        # Variation
        offspring = tools.selTournamentDCD(pop, len(pop))
        offspring = [toolbox.clone(ind) for ind in offspring]

        # Apply crossover and mutation
        for i in range(0, len(offspring), 2):
            if random.random() < CXPB and i + 1 < len(offspring):
                toolbox.mate(offspring[i], offspring[i + 1])
            toolbox.mutate(offspring[i])
            toolbox.mutate(offspring[i + 1] if i + 1 < len(offspring) else offspring[i])

            
            # Invalidate fitness
            del offspring[i].fitness.values
            if i + 1 < len(offspring):
                del offspring[i + 1].fitness.values


        # Evaluate invalid individuals
        invalid = [ind for ind in offspring if not ind.fitness.valid]
        fitnesses = map(toolbox.evaluate, invalid)
        for ind, fit in zip(invalid, fitnesses):
            ind.fitness.values = fit

        # Select next population
        pop = toolbox.select(pop + offspring, POP_SIZE)

        # Optional: progress logging
        if gen % 10 == 0:
            print(f"Gen {gen}: best crowding front size = {len(tools.sortNondominated(pop, k=len(pop), first_front_only=True)[0])}")

    # Extract Pareto front
    fronts = tools.sortNondominated(pop, k=len(pop), first_front_only=True)
    pareto_front = fronts[0]

    # Example: print or return
    print(f"Pareto front size: {len(pareto_front)}")
    for i, ind in enumerate(pareto_front[:10]):  # show first 10
        print(f"[{i}] fitness={ind.fitness.values}, x={list(map(lambda v: round(v,3), ind))}")

    return pareto_front, pop
