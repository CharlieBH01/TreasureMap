from deap import base, creator, tools, algorithms
import models.ThermalCalcs as Thermal
import models.structural as Structural
from models.Geometries2 import Profile_C, Layer, Material, SFS, BuildUp, Slab, Fixing, FixingArrangement, Bracket, BracketArrangement, Facade
import RainscreenSFS
import random
import math

# ==========
# CONFIG
# ==========
random.seed(42)  # for reproducibility
N_VARS = 8  # number of design variables (e.g., panel dimensions, spacings, material indices)
POP_SIZE = 152
N_GEN = 1000
CXPB = 0.9   # crossover probability
MUTPB = 0.15  # mutation probability
TOURN_SIZE = 2
ETA_CX = 20  # SBX crossover distribution index
ETA_MUT = 20 # Polynomial mutation distribution index

# Variable bounds (min,max) per variable — replace with your real bounds
BOUNDS = [
    (1,25), #Index of kinspan data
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
    steel = Material(name="Steel", conductivity=50.0, E=205e9, density=7850.0)
    profile = Structural.lookupSectionRow(int(ind[0]), steel)
    layer0thickness = 0.3
    layer1thickness = 0.0125
    layer2thickness = 0.05
    layer3thickness = 0.015

    buildup = BuildUp(claddingType="Ceramic Open Jointed Rainscreen", backingType="SFS",
        layers = [
        Layer("insulation", position=0, thickness=layer0thickness, material=Material(name="insulation", conductivity=0.035)),
        Layer("external sheathing", position=1, thickness=layer1thickness, material=Material(name="sheathing", conductivity=0.187)),
        Layer("internal air cavity", position=2, thickness=layer2thickness, material=Material(name="air cavity", resistance=0.13)),
        Layer("plasterboard", position=3, thickness=layer3thickness, material=Material(name="plasterboard", conductivity=0.25))
    ])
    mineralWool = Material(name="Mineral Wool", conductivity=0.035)
    insulation: Layer = Layer(name="SFS Insulation", position=0, thickness=ind[1], material=mineralWool)
    sfs = SFS(n_studs_hor=ind[3], h_wall=3.5, steel=steel, spacingHor=ind[3], sectionHor=profile, sectionVert=profile, insulation=insulation)

    slab = Slab(
        L_slab=1.0,
        ThermalBridge=0.026,
        h_wall=3.5,
    )

    fixing = Fixing(
        conductivity=17.0,
        diameter=0.005
    )

    fixingArrangement = FixingArrangement(
        fixing=fixing,
        spacing_Hor = ind[4],
        spacing_Vert = ind[5],
        layer_penetrated=0,
        buildup=buildup
    )
    rainscreenBracket = Bracket()
    rainscreenBracket.Chi_b = 0.028 # typical value for a bracket thermal bridge
    rainscreenBracketArrangement = BracketArrangement(bracket=rainscreenBracket, spacing_bracket_vert=ind[6], spacing_bracket_hor=ind[7])
    facade = Facade(
        buildup=buildup,
        slab=slab,
        fixingArrangement=fixingArrangement,
        bracketArrangement=rainscreenBracketArrangement,
    )

    U_total = RainscreenSFS.U_total(facade=facade)
    I_Utilisation = Structural.calcUtilisation_SFS(sfs, buildup, windLoad=1500.0)
    # make it negative for minimisation:
    obj1 = -U_total
    obj2 = -I_Utilisation
    return (obj1, obj2) #Ensure comma at the end for tuple (even if single objective)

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
creator.create("FitnessObjective", base.Fitness, weights=(1.0, 1.0))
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
