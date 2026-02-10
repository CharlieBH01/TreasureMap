from deap import base, creator, tools, algorithms
import models.fakes
import random
import math

# ==========
# CONFIG
# ==========

def GA() -> None:
    random.seed(42)  # for reproducibility
    N_VARS = 4  # number of design variables (e.g., panel dimensions, spacings, material indices)
    POP_SIZE = 150
    N_GEN = 120
    CXPB = 0.9   # crossover probability
    MUTPB = 0.1  # mutation probability
    TOURN_SIZE = 2
    ETA_CX = 20  # SBX crossover distribution index
    ETA_MUT = 20 # Polynomial mutation distribution index

    # Variable bounds (min,max) per variable — replace with your real bounds
    BOUNDS = [
        (-10, 10),
        (-10, 10),
        (-10, 10),
        (-10, 10)
    ]

    # ==========
    # PLACEHOLDERS you will implement
    # ==========

    def evaluate(ind):
        """
        Compute ALL objectives for a given individual.
        Return a tuple of floats (obj1, obj2, ..., objK).
        Example façade objectives (replace):
        - Minimise cost
        - Minimise U-value or energy (kWh)
        - Maximise daylight (⇒ as minimisation use -daylight or 1/daylight)
        - Minimise embodied carbon
        """
        # --- Placeholder: unpack variables ---
        x = ind[0]
        y = ind[1]
        x1 = ind[2]
        x2 = ind[3]


        # --- Placeholder: call your sims/estimators ---
        f1answer = models.fakes.f1(x, y)
        f2answer = models.fakes.f2(x1, x2)

        # --- Placeholder: convert maximisation to minimisation if needed ---
        obj1 = -f1answer
        obj2 = -f2answer

        # Return a tuple — ensure consistent order
        return (obj1, obj2)  # <<< replace with real objectives


    def is_feasible(ind):
        """
        Return True/False to indicate constraint satisfaction.
        Put ALL hard constraints here (structural, geometric, code-compliance).
        Examples:
        - Slenderness limits
        - Panel aspect ratio
        - Deflection/serviceability
        - Thermal bridging constraints
        - Fire/safety rules
        """
        # --- Placeholder: check constraints ---
        # if not structural_ok(ind): return False
        # if not geometry_ok(ind): return False
        # if not thermal_ok(ind): return False
        return True  # <<< replace with real checks


    def repair(ind):
        """
        Enforce feasibility by projection or correction.
        Called after crossover/mutation and before evaluation.
        Examples:
        - Snap discrete variables (e.g., material index) to integers
        - Clip within bounds
        - Adjust coupled vars (e.g., preserve glazing ratio)
        """
        # Clip to bounds
        for i, (lo, hi) in enumerate(BOUNDS):
            ind[i] = min(max(ind[i], lo), hi)

        # Example: round a material index variable
        # material_idx = round(ind[4])
        # ind[4] = min(max(material_idx, 0), MAX_MATERIAL_INDEX)

        # If special coupling: e.g., keep width*height <= area_max, etc.
        # ind = enforce_coupling(ind)

        return ind


    # ==========
    # DEAP setup
    # ==========

    # Multi-objective minimisation: set -1 for each objective
    # Update the number of weights to your number of objectives
    creator.create("FitnessMax", base.Fitness, weights=(1.0, 1.0))
    creator.create("Individual", list, fitness=creator.FitnessMax)

    toolbox = base.Toolbox()

    # Initialise variables uniformly within bounds
    def init_var(i):
        lo, hi = BOUNDS[i]
        return random.uniform(lo, hi)

    def init_ind():
        return creator.Individual([init_var(i) for i in range(N_VARS)])

    toolbox.register("individual", init_ind)
    toolbox.register("population", tools.initRepeat, list, toolbox.individual)

    # Variation operators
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
            return (PENALTY, PENALTY)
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
            offspring = tools.selTournamentDCD(pop, len(pop), k=TOURN_SIZE)
            offspring = [toolbox.clone(ind) for ind in offspring]

            # Apply crossover and mutation
            for i in range(0, len(offspring), 2):
                if random.random() < CXPB and i + 1 < len(offspring):
                    toolbox.mate(offspring[i], offspring[i + 1])
                toolbox.mutate(offspring[i])
                toolbox.mutate(offspring[i + 1] if i + 1 < len(offspring) else offspring[i])

                # Invalidate fitness
                offspring[i].fitness.values = ()
                if i + 1 < len(offspring):
                    offspring[i + 1].fitness.values = ()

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
