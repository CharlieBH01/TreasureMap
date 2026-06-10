from deap import base, creator, tools, algorithms
import models.ThermalCalcs as Thermal
import models.structural as Structural
import models.sustainability as Sustainability
from models.Geometries2 import Profile_C, Layer, Material, SFS, BuildUp, Slab, Fixing, FixingArrangement, Bracket, BracketArrangement, Facade
import RainscreenSFS
import random
import math
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
import csv
import os

# ==========
# CONFIG
# ==========
N_VARS = 8  # number of design variables (e.g., panel dimensions, spacings, material indices)
POP_SIZE = 152
N_GEN = 2000
CXPB = 1.0   # crossover probability
MUTPB = 0.1  # mutation probability
TOURN_SIZE = 2
ETA_CX = 5   # SBX crossover distribution index (lowered from 20 for more exploration)
ETA_MUT = 5  # Polynomial mutation distribution index (lowered from 20 for more exploration)

# Feasibility limits — solutions exceeding these are penalised
LIMIT_U_TOTAL   = 0.2   # W/m²K  — max allowable U-value
LIMIT_I_UTIL    = 0.9    # ratio  — structural failure above 1.0
LIMIT_EC        = 300.0  # kgCO2e — max allowable embodied carbon

# Variable bounds (min,max) per variable — replace with your real bounds
BOUNDS = [
    (1,25), #Index of kinspan data              x0
    (0,0.15),#insulationDepth                   x1
    (1,6),#n_studs_hor                          x2
    (0.1,0.6),#studSpacingHor                   x3
    (0.3,1.5),#fixingSpacing_Hor                x4
    (0.3,1.5),#fixingSpacing_Vert               x5
    (0.3,1.5),#rainscreen_bracket_spacing_vert  x6
    (0.3,1.5)#rainscreen_bracket_spacing_hor    x7
    ]

# Discrete variable configuration
INSULATION_VALUES = [0.05, 0.075, 0.10, 0.125, 0.15]  # manufacturer slab sizes (m)
VAR_TYPES = ['int', 'discrete', 'int', 'continuous', 'continuous', 'continuous', 'continuous', 'continuous']

# ==========
# PLACEHOLDERS you will implement
# ==========

def evaluate(ind):
    """
    Compute ALL objectives for a given individual.
    Return a tuple of floats
    
    """
    steel = Material(name="Steel", conductivity=50.0, E=205e9, density=7850.0, CO2=2.91)  # 2.91 kgCO2e/kg (A1-3, cold-rolled galvanised steel)
    profile = Structural.lookupSectionRow(int(ind[0]), steel)
    
    buildup = BuildUp(claddingType="Ceramic Open Jointed Rainscreen", backingType="SFS",
        layers = [
        Layer("insulation", position=0, thickness=0.3, material=Material(name="insulation", conductivity=0.035)),
        Layer("external sheathing", position=1, thickness=0.0125, material=Material(name="sheathing", conductivity=0.187)),
        Layer("internal air cavity", position=2, thickness=0.05, material=Material(name="air cavity", resistance=0.13)),
        Layer("plasterboard", position=3, thickness=0.015, material=Material(name="plasterboard", conductivity=0.25))
    ])
    mineralWool = Material(name="Mineral Wool", conductivity=0.035)
    insulation: Layer = Layer(name="SFS Insulation", position=0, thickness=ind[1], material=mineralWool)
    sfs = SFS(location="oversail", n_studs_hor=int(ind[2]), h_wall=3.5, steel=steel, spacingHor=ind[3], sectionHor=profile, sectionVert=profile, insulation=insulation)
    buildup.sfs = sfs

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
    EC = Sustainability.calcEC_Facade(facade)
    U_total = RainscreenSFS.U_total(facade=facade)
    I_Utilisation = Structural.calcUtilisation_SFS(sfs, buildup, windLoad=1500.0)
    # Negate all three objectives (DEAP maximises → minimise U, I_Util, EC)
    obj1 = -U_total
    obj2 = -I_Utilisation
    obj3 = -EC
    return (obj1, obj2, obj3)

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
    # Snap discrete/integer genes that SBX crossover may have interpolated
    ind[0] = float(round(ind[0]))
    ind[1] = min(INSULATION_VALUES, key=lambda v: abs(v - ind[1]))
    ind[2] = float(round(ind[2]))
    return ind


def mutMixed(individual, indpb, eta):
    """Custom mutator: integer snap for indices 0,2; discrete choice for index 1;
    polynomial bounded mutation for continuous genes."""
    for i, vtype in enumerate(VAR_TYPES):
        if random.random() >= indpb:
            continue
        lo, hi = BOUNDS[i]
        if vtype == 'int':
            individual[i] = float(random.randint(int(lo), int(hi)))
        elif vtype == 'discrete':
            individual[i] = random.choice(INSULATION_VALUES)
        else:
            x = individual[i]
            delta1 = (x - lo) / (hi - lo)
            delta2 = (hi - x) / (hi - lo)
            u = random.random()
            mut_pow = 1.0 / (eta + 1.0)
            if u < 0.5:
                xy = 1.0 - delta1
                val = 2.0 * u + (1.0 - 2.0 * u) * (xy ** (eta + 1))
                deltaq = val ** mut_pow - 1.0
            else:
                xy = 1.0 - delta2
                val = 2.0 * (1.0 - u) + 2.0 * (u - 0.5) * (xy ** (eta + 1))
                deltaq = 1.0 - val ** mut_pow
            individual[i] = min(max(x + deltaq * (hi - lo), lo), hi)
    return (individual,)


# ==========
# DEAP setup
# ==========

# Multi-objective: The weights correspond to the objectives, set negative for minimisation
creator.create("FitnessObjective", base.Fitness, weights=(1.0, 1.0, 1.0))
creator.create("Individual", list, fitness=creator.FitnessObjective)

toolbox = base.Toolbox()

# Initialise variables within bounds, respecting discrete types
def init_var(i):
    lo, hi = BOUNDS[i]
    vtype = VAR_TYPES[i]
    if vtype == 'int':
        return float(random.randint(int(lo), int(hi)))
    elif vtype == 'discrete':
        return random.choice(INSULATION_VALUES)
    else:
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

toolbox.register("mutate", mutMixed, indpb=1.0 / N_VARS, eta=ETA_MUT)

toolbox.register("select", tools.selNSGA2)

# Evaluation with feasibility handling
def evaluate_with_constraints(ind):
    ind = repair(ind)
    result = evaluate(ind)       # returns (-U_total, -I_Util, -EC)
    U_total  = -result[0]        # recover raw positive values
    I_Util   = -result[1]
    EC       = -result[2]
    if U_total > LIMIT_U_TOTAL or I_Util > LIMIT_I_UTIL or EC > LIMIT_EC:
        return (-1e6, -1e6, -1e6)   # very bad fitness (DEAP maximises)
    return result

toolbox.register("evaluate", evaluate_with_constraints)

# ==========
# MAIN LOOP
# ==========

def run():
    multiprocessing.freeze_support()
    random.seed(42)
    if os.path.exists("ga_log.csv"):
        os.remove("ga_log.csv")
    pool = ProcessPoolExecutor()
    toolbox.register("map", lambda f, it: list(pool.map(f, it)))

    # Initial population
    pop = toolbox.population(n=POP_SIZE)
    for ind in pop:
        repair(ind)

    # Evaluate initial population
    fitnesses = list(toolbox.map(toolbox.evaluate, pop))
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
            repair(offspring[i])
            if i + 1 < len(offspring):
                repair(offspring[i + 1])

            # Invalidate fitness
            del offspring[i].fitness.values
            if i + 1 < len(offspring):
                del offspring[i + 1].fitness.values


        # Evaluate invalid individuals
        invalid = [ind for ind in offspring if not ind.fitness.valid]
        fitnesses = toolbox.map(toolbox.evaluate, invalid)
        for ind, fit in zip(invalid, fitnesses):
            ind.fitness.values = fit

        # Log before selection so dominated individuals are visible in the CSV
        if gen % 10 == 0:
            combined = pop + offspring
            front_size = len(tools.sortNondominated(combined, k=len(combined), first_front_only=True)[0])
            print(f"Gen {gen}: Pareto front size = {front_size} / {len(combined)}")
            csv_path = "ga_log.csv"
            write_header = not os.path.exists(csv_path)
            # Tag each individual with its Pareto rank in the combined pool
            fronts = tools.sortNondominated(combined, k=len(combined))
            rank_map = {}
            for rank, front in enumerate(fronts, start=1):
                for ind in front:
                    rank_map[id(ind)] = rank
            with open(csv_path, "a", newline="") as f:
                writer = csv.writer(f)
                if write_header:
                    writer.writerow(["gen", "rank"] + [f"x{i}" for i in range(N_VARS)] + ["U_total", "I_Util", "EC"])
                for ind in combined:
                    writer.writerow([gen, rank_map[id(ind)]] + list(ind) + [-v for v in ind.fitness.values])

        # Select next population
        pop = toolbox.select(pop + offspring, POP_SIZE)

    # Extract Pareto front
    fronts = tools.sortNondominated(pop, k=len(pop), first_front_only=True)
    pareto_front = fronts[0]

    pool.shutdown(wait=True)

    # Example: print or return
    print(f"Pareto front size: {len(pareto_front)}")
    for i, ind in enumerate(pareto_front[:10]):  # show first 10
        print(f"[{i}] fitness={ind.fitness.values}, x={list(map(lambda v: round(v,3), ind))}")

    return pareto_front, pop


if __name__ == "__main__":
    run()
