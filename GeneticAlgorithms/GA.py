"""Config-driven NSGA-II facade optimiser (DEAP).

The optimiser knows nothing about facades beyond a numeric design vector: the
variables are whichever parameters the FacadeConfig sets as ranges, decoded
back to scalars and merged with the fixed values before each evaluation. The
facade physics live in configurator.assembly / the calc modules.

Sign convention: DEAP maximises, so evaluation returns each objective NEGATED;
ga_log.csv stores the raw positive values (the writer flips the sign back).
"""
from dataclasses import dataclass
from typing import Optional
from concurrent.futures import ProcessPoolExecutor
import multiprocessing
import random
import csv
import json
import os

from deap import base, creator, tools

import models.structural as Structural
import models.sustainability as Sustainability
import RainscreenSFS
from configurator import constants as C
from configurator.assembly import build_facade
from configurator.config import FacadeConfig, Range
from configurator.parameters import get_spec

OBJECTIVE_NAMES = ["U_total", "I_Util", "EC"]


# ==========
# Variable spec — derived from the config's ranged parameters
# ==========

@dataclass(frozen=True)
class VarSpec:
    key: str
    vtype: str                       # 'int' | 'discrete' | 'continuous'
    lo: float
    hi: float
    choices: Optional[tuple] = None  # discrete value set


def build_variable_spec(config: FacadeConfig) -> list[VarSpec]:
    """One VarSpec per ranged parameter, in registry order."""
    varspec = []
    for key in config.ranged_keys():
        spec = get_spec(key)
        rng: Range = config.values[key]
        if spec.vtype == "discrete":
            choices = tuple(rng.set) if rng.set else spec.choices
            varspec.append(VarSpec(key, "discrete", min(choices), max(choices), choices))
        else:
            varspec.append(VarSpec(key, spec.vtype, rng.lo, rng.hi))
    return varspec


def decode(ind, varspec: list[VarSpec]) -> dict:
    """Design vector -> {param_key: properly-typed scalar}."""
    values = {}
    for x, v in zip(ind, varspec):
        if v.vtype == "int":
            values[v.key] = int(round(x))
        elif v.vtype == "discrete":
            values[v.key] = min(v.choices, key=lambda c: abs(c - x))
        else:
            values[v.key] = float(x)
    return values


# ==========
# Evaluation — runs in worker processes
# ==========
# The fixed values and varspec reach workers via the pool initializer (module
# globals), keeping _evaluate_individual a picklable top-level function under
# Windows spawn.

_WORKER_FIXED: Optional[dict] = None
_WORKER_VARSPEC: Optional[list] = None


def _init_worker(fixed_values: dict, varspec: list):
    global _WORKER_FIXED, _WORKER_VARSPEC
    _WORKER_FIXED = fixed_values
    _WORKER_VARSPEC = varspec


def _evaluate_individual(ind):
    values = {**_WORKER_FIXED, **decode(ind, _WORKER_VARSPEC)}
    facade, sfs, buildup = build_facade(values)
    # float() casts strip numpy scalar types so results stay JSON serializable
    EC = float(Sustainability.calcEC_Facade(facade))
    U_total = float(RainscreenSFS.U_total(facade=facade))
    I_Util = float(Structural.calcUtilisation_SFS(sfs, buildup, windLoad=values["wind_load"]))
    if U_total > C.LIMIT_U_TOTAL or I_Util > C.LIMIT_I_UTIL or EC > C.LIMIT_EC:
        return (C.PENALTY, C.PENALTY, C.PENALTY)
    return (-U_total, -I_Util, -EC)


# ==========
# Genetic operators — generic over the variable spec
# ==========

def repair(ind, varspec: list[VarSpec]):
    """Clamp genes into bounds and snap int/discrete genes that SBX crossover
    may have interpolated continuously."""
    for i, v in enumerate(varspec):
        x = min(max(ind[i], v.lo), v.hi)
        if v.vtype == "int":
            x = float(round(x))
        elif v.vtype == "discrete":
            x = min(v.choices, key=lambda c: abs(c - x))
        ind[i] = x
    return ind


def mutMixed(individual, indpb, eta, varspec: list[VarSpec]):
    """Per-gene mutation: resample int genes, re-pick discrete genes,
    polynomial bounded mutation for continuous genes."""
    for i, v in enumerate(varspec):
        if random.random() >= indpb:
            continue
        if v.vtype == "int":
            individual[i] = float(random.randint(int(v.lo), int(v.hi)))
        elif v.vtype == "discrete":
            individual[i] = random.choice(v.choices)
        else:
            lo, hi = v.lo, v.hi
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


def _init_var(v: VarSpec) -> float:
    if v.vtype == "int":
        return float(random.randint(int(v.lo), int(v.hi)))
    elif v.vtype == "discrete":
        return random.choice(v.choices)
    return random.uniform(v.lo, v.hi)


# ==========
# DEAP setup
# ==========
# Guarded: under Django the process is long-lived and run() may be called more
# than once; creator.create raises on re-registration.

if not hasattr(creator, "FitnessObjective"):
    creator.create("FitnessObjective", base.Fitness, weights=(1.0, 1.0, 1.0))
if not hasattr(creator, "Individual"):
    creator.create("Individual", list, fitness=creator.FitnessObjective)


def make_toolbox(varspec: list[VarSpec]) -> base.Toolbox:
    toolbox = base.Toolbox()

    def init_ind():
        return creator.Individual([_init_var(v) for v in varspec])

    toolbox.register("individual", init_ind)
    toolbox.register("population", tools.initRepeat, list, toolbox.individual)
    toolbox.register("mate", tools.cxSimulatedBinaryBounded,
                     low=[v.lo for v in varspec],
                     up=[v.hi for v in varspec],
                     eta=C.ETA_CX)
    toolbox.register("mutate", mutMixed, indpb=1.0 / len(varspec), eta=C.ETA_MUT,
                     varspec=varspec)
    toolbox.register("select", tools.selNSGA2)
    toolbox.register("evaluate", _evaluate_individual)
    return toolbox


# ==========
# MAIN LOOP
# ==========

def run(config: Optional[FacadeConfig] = None, log_path: str = "ga_log.csv",
        progress=None) -> dict:
    """Run the NSGA-II optimisation for the config's ranged parameters.

    config: defaults to the historic 8-variable optimisation.
    progress: optional callback(gen, n_gen, front_size).
    Returns a structured result dict (variables, fixed values, Pareto front).
    """
    multiprocessing.freeze_support()
    if config is None:
        config = FacadeConfig.default_ga_config()

    varspec = build_variable_spec(config)
    if not varspec:
        raise ValueError(
            "No ranged parameters — nothing to optimise. "
            "Use configurator.calculator.calculate_characteristics instead."
        )
    fixed_values = config.fixed_values()

    seed = config.ga.get("seed", C.SEED)
    n_gen = config.ga.get("n_gen", C.N_GEN)
    pop_size = config.ga.get("pop_size", C.POP_SIZE)
    pop_size = max(4, (pop_size + 3) // 4 * 4)  # selTournamentDCD needs a multiple of 4
    log_every = config.ga.get("log_every", 10)
    random.seed(seed)

    # Serial paths (init/repair/logging) use the same globals as the workers
    _init_worker(fixed_values, varspec)
    toolbox = make_toolbox(varspec)

    if os.path.exists(log_path):
        os.remove(log_path)
    meta_path = os.path.splitext(log_path)[0] + ".meta.json"
    with open(meta_path, "w") as f:
        json.dump({
            "variables": [v.key for v in varspec],
            "fixed_values": fixed_values,
            "objectives": OBJECTIVE_NAMES,
            "seed": seed, "pop_size": pop_size, "n_gen": n_gen,
        }, f, indent=2)

    pool = ProcessPoolExecutor(initializer=_init_worker,
                               initargs=(fixed_values, varspec))
    toolbox.register("map", lambda f, it: list(pool.map(f, it)))

    # Initial population
    pop = toolbox.population(n=pop_size)
    for ind in pop:
        repair(ind, varspec)

    fitnesses = list(toolbox.map(toolbox.evaluate, pop))
    for ind, fit in zip(pop, fitnesses):
        ind.fitness.values = fit

    # The crowding-distance sorting must be applied before the main loop
    pop = toolbox.select(pop, len(pop))

    for gen in range(1, n_gen + 1):
        # Variation
        offspring = tools.selTournamentDCD(pop, len(pop))
        offspring = [toolbox.clone(ind) for ind in offspring]

        for i in range(0, len(offspring), 2):
            if random.random() < C.CXPB and i + 1 < len(offspring):
                toolbox.mate(offspring[i], offspring[i + 1])
            toolbox.mutate(offspring[i])
            toolbox.mutate(offspring[i + 1] if i + 1 < len(offspring) else offspring[i])
            repair(offspring[i], varspec)
            if i + 1 < len(offspring):
                repair(offspring[i + 1], varspec)

            del offspring[i].fitness.values
            if i + 1 < len(offspring):
                del offspring[i + 1].fitness.values

        invalid = [ind for ind in offspring if not ind.fitness.valid]
        fitnesses = toolbox.map(toolbox.evaluate, invalid)
        for ind, fit in zip(invalid, fitnesses):
            ind.fitness.values = fit

        # Log before selection so dominated individuals are visible in the CSV
        if gen % log_every == 0:
            combined = pop + offspring
            fronts = tools.sortNondominated(combined, k=len(combined))
            front_size = len(fronts[0])
            print(f"Gen {gen}: Pareto front size = {front_size} / {len(combined)}")
            if progress is not None:
                progress(gen, n_gen, front_size)
            rank_map = {}
            for rank, front in enumerate(fronts, start=1):
                for ind in front:
                    rank_map[id(ind)] = rank
            write_header = not os.path.exists(log_path)
            with open(log_path, "a", newline="") as f:
                writer = csv.writer(f)
                if write_header:
                    writer.writerow(["gen", "rank"] + [v.key for v in varspec]
                                    + OBJECTIVE_NAMES)
                for ind in combined:
                    dec = decode(ind, varspec)
                    writer.writerow([gen, rank_map[id(ind)]]
                                    + [dec[v.key] for v in varspec]
                                    + [-v for v in ind.fitness.values])

        pop = toolbox.select(pop + offspring, pop_size)

    pool.shutdown(wait=True)

    # Extract the Pareto front, excluding penalty-sentinel (infeasible) designs
    pareto_front = tools.sortNondominated(pop, k=len(pop), first_front_only=True)[0]
    pareto = []
    n_infeasible = 0
    for ind in pareto_front:
        objs = [-v for v in ind.fitness.values]
        if any(o >= 1e5 for o in objs):
            n_infeasible += 1
            continue
        pareto.append({
            "variables": decode(ind, varspec),
            "objectives": dict(zip(OBJECTIVE_NAMES, objs)),
        })
    pareto.sort(key=lambda d: d["objectives"]["U_total"])

    print(f"Pareto front size: {len(pareto)} feasible ({n_infeasible} infeasible excluded)")
    for i, d in enumerate(pareto[:10]):
        print(f"[{i}] objectives={d['objectives']}, x={d['variables']}")

    return {
        "status": "optimised",
        "variables": [v.key for v in varspec],
        "fixed_values": fixed_values,
        "pareto": pareto,
        "n_infeasible": n_infeasible,
        "n_gen": n_gen,
        "pop_size": pop_size,
        "seed": seed,
        "log_path": os.path.abspath(log_path),
    }


if __name__ == "__main__":
    run()
