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
import itertools
import random
import math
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
from configurator.parameters import ConfigError, get_spec
from configurator.sections import DEPTH_M_BY_ROW

# Display/report order (CSV header, meta, chart, table). I_Util is shown but is
# NOT a GA objective — see FITNESS_OBJECTIVES.
OBJECTIVE_NAMES = ["U_total", "I_Util", "EC"]
# What NSGA-II actually minimises. I_Util is a feasibility check, not optimised,
# so it is kept out of the fitness tuple entirely (out of domination AND crowding).
FITNESS_OBJECTIVES = ["U_total", "EC"]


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
    step: Optional[float] = None     # manufacturer's grid step for a continuous var;
                                     # makes it enumerable and snappable (see repair)


def build_variable_spec(config: FacadeConfig) -> list[VarSpec]:
    """One VarSpec per ranged parameter, in registry order. Cross-parameter
    constraints are narrowed into the choice sets here, so the searched space
    is feasible by construction wherever possible."""
    varspec = []
    for key in config.ranged_keys():
        spec = get_spec(key)
        rng: Range = config.values[key]
        if spec.vtype == "discrete":
            if rng.set:
                choices = tuple(rng.set)
            else:
                choices = tuple(c for c in spec.choices if rng.lo <= c <= rng.hi)
            if not choices:
                raise ConfigError(f"'{key}': no discrete choices within the given range")
            varspec.append(VarSpec(key, "discrete", min(choices), max(choices), choices))
        else:
            varspec.append(VarSpec(key, spec.vtype, rng.lo, rng.hi, step=spec.step))
    return _narrow_cross_constraints(varspec, config)


def _narrow_cross_constraints(varspec: list[VarSpec], config: FacadeConfig) -> list[VarSpec]:
    """Insulation cannot be deeper than the stud (section depth). Narrow the
    choice sets so the constraint holds by construction; only the both-ranged
    case still needs per-individual repair (make_cross_repair)."""
    by_key = {v.key: i for i, v in enumerate(varspec)}
    fixed = config.fixed_values()
    if fixed.get("match_insulation_to_section"):
        # Insulation is derived per individual (== profile depth); nothing to narrow
        return varspec
    i_sec = by_key.get("section_row")
    i_ins = by_key.get("sfs_insulation_depth")

    def replace(i, choices):
        v = varspec[i]
        varspec[i] = VarSpec(v.key, v.vtype, min(choices), max(choices), tuple(choices))

    if i_sec is None and i_ins is not None:
        # Section fixed: only insulation depths that fit it are searchable
        depth = DEPTH_M_BY_ROW[int(fixed["section_row"])]
        choices = [c for c in varspec[i_ins].choices if c <= depth]
        if not choices:
            raise ConfigError(
                f"No insulation depth option fits the selected section depth ({depth} m)")
        replace(i_ins, choices)
    elif i_sec is not None:
        # Section ranged: drop rows too shallow for the (fixed or minimum
        # ranged) insulation depth
        min_ins = (fixed["sfs_insulation_depth"] if i_ins is None
                   else min(varspec[i_ins].choices))
        rows = [r for r in varspec[i_sec].choices if DEPTH_M_BY_ROW[int(r)] >= min_ins]
        if not rows:
            raise ConfigError(
                f"No section in the depth range is deep enough for the "
                f"insulation depth ({min_ins} m)")
        replace(i_sec, rows)
    return varspec


def make_cross_repair(varspec: list[VarSpec], fixed_values: dict):
    """Per-individual constraint for the both-ranged case: snap the insulation
    gene down to the deepest choice that fits the individual's section. The
    build-time narrowing guarantees a fitting choice exists for every row.
    Returns None when the constraint can't bind (handled at build time)."""
    if fixed_values.get("match_insulation_to_section"):
        return None  # insulation is derived in the worker, never a gene
    keys = [v.key for v in varspec]
    if "section_row" not in keys or "sfs_insulation_depth" not in keys:
        return None
    i_sec = keys.index("section_row")
    i_ins = keys.index("sfs_insulation_depth")
    ins_choices = varspec[i_ins].choices

    def cross(ind):
        depth = DEPTH_M_BY_ROW[int(ind[i_sec])]
        if ind[i_ins] > depth:
            ind[i_ins] = max(c for c in ins_choices if c <= depth)
        return ind

    return cross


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
_WORKER_TARGETS: Optional[dict] = None


def _init_worker(fixed_values: dict, varspec: list, targets: dict):
    global _WORKER_FIXED, _WORKER_VARSPEC, _WORKER_TARGETS
    _WORKER_FIXED = fixed_values
    _WORKER_VARSPEC = varspec
    _WORKER_TARGETS = targets


def _evaluate_individual(ind):
    """Returns (fitness_tuple, I_Util). The fitness drives NSGA-II on
    (U_total, EC) only; I_Util is computed for the feasibility check and carried
    back for display, never as a fitness component."""
    values = {**_WORKER_FIXED, **decode(ind, _WORKER_VARSPEC)}
    if values.get("match_insulation_to_section"):
        # Insulation depth is derived from the candidate profile, not searched
        values["sfs_insulation_depth"] = DEPTH_M_BY_ROW[int(values["section_row"])]
    facade, system, buildup = build_facade(values)
    # float() casts strip numpy scalar types so results stay JSON serializable
    EC = float(Sustainability.calcEC_Facade(facade))
    if values.get("facade_type", "rainscreen") == "stick":
        # Thermal not modelled yet: stub U_total and never fail the U gate.
        U_total = C.STICK_U_STUB
        u_limit = C.LIMIT_U_TOTAL_STICK
        I_Util = float(Structural.calcUtilisation_Mullion(system, windLoad=values["wind_load"]))
    else:
        U_total = float(RainscreenSFS.U_total(facade=facade))
        u_limit = _WORKER_TARGETS["U_total"]
        I_Util = float(Structural.calcUtilisation_SFS(system, buildup, windLoad=values["wind_load"]))
    t = _WORKER_TARGETS
    # All three are feasibility checks; only U_total and EC are minimised
    if U_total > u_limit or I_Util > t["I_Util"] or EC > t["EC"]:
        return ((C.PENALTY, C.PENALTY), I_Util)
    return ((-U_total, -EC), I_Util)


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
        elif v.step:
            # Snap continuous-with-step genes onto the manufacturer's grid so
            # decoded designs are grid-aligned (kills near-duplicates).
            x = min(max(v.lo + round((x - v.lo) / v.step) * v.step, v.lo), v.hi)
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
    creator.create("FitnessObjective", base.Fitness, weights=(1.0, 1.0))  # U_total, EC
if not hasattr(creator, "Individual"):
    creator.create("Individual", list, fitness=creator.FitnessObjective)


def _display_objectives(ind) -> dict:
    """Build the {U_total, I_Util, EC} display dict from the 2-tuple fitness
    plus the carried I_Util attribute."""
    u, ec = (-v for v in ind.fitness.values)
    return {"U_total": u, "I_Util": getattr(ind, "i_util", float("nan")), "EC": ec}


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
# Search-space sizing & exhaustive enumeration
# ==========
# A small, fully-enumerable space is better served by evaluating every design
# than by a GA: the result is guaranteed-optimal and duplicate-free. A variable
# is enumerable if it is discrete/int, or continuous WITH a manufacturer's step.

def _var_grid(v: VarSpec) -> Optional[list]:
    """The exhaustive value list for a variable, or None if it isn't enumerable
    (a continuous variable with no manufacturer's step)."""
    if v.vtype == "discrete":
        return [float(c) for c in v.choices]
    if v.vtype == "int":
        return [float(x) for x in range(int(v.lo), int(v.hi) + 1)]
    if v.vtype == "continuous" and v.step:
        n = int(math.floor((v.hi - v.lo) / v.step + 1e-9))
        return [min(v.lo + k * v.step, v.hi) for k in range(n + 1)]
    return None


def estimate_design_space(varspec: list[VarSpec], fixed_values: dict):
    """Return (count, enumerable). `enumerable` is False (and count None) when any
    ranged variable is a stepless continuous param. The section/insulation depth
    coupling is counted exactly (valid pairs), not as a naive product."""
    cards = {}
    for v in varspec:
        grid = _var_grid(v)
        if grid is None:
            return None, False
        cards[v.key] = len(grid)

    keys = set(cards)
    matched = bool(fixed_values.get("match_insulation_to_section"))
    total = 1
    if not matched and "section_row" in keys and "sfs_insulation_depth" in keys:
        by_key = {v.key: v for v in varspec}
        sec, ins = by_key["section_row"], by_key["sfs_insulation_depth"]
        pairs = sum(
            sum(1 for c in ins.choices if c <= DEPTH_M_BY_ROW[int(r)])
            for r in sec.choices
        )
        total = pairs
        for k, c in cards.items():
            if k not in ("section_row", "sfs_insulation_depth"):
                total *= c
    else:
        for c in cards.values():
            total *= c
    return total, True


def enumerate_designs(varspec: list[VarSpec], cross_repair=None):
    """Yield every distinct feasible design as a repaired Individual. The
    section/insulation cross-repair collapses over-deep insulation onto the
    deepest fitting choice, so duplicates are filtered by decoded-design key."""
    grids = [_var_grid(v) for v in varspec]
    seen = set()
    for combo in itertools.product(*grids):
        ind = creator.Individual(list(combo))
        repair(ind, varspec)
        if cross_repair is not None:
            cross_repair(ind)
        key = tuple(decode(ind, varspec).values())
        if key in seen:
            continue
        seen.add(key)
        yield ind


def auto_size(space_count: Optional[int], n_vars: int, enumerable: bool):
    """Pick (pop_size, n_gen) from the problem size. pop scales with the number
    of variables; generations target ~AUTO_COVERAGE passes over an enumerable
    space, capped. Used only when the user didn't pin them."""
    pop = max(C.AUTO_POP_MIN, min(C.AUTO_POP_MAX, C.AUTO_POP_PER_VAR * n_vars))
    pop = max(4, (pop + 3) // 4 * 4)  # selTournamentDCD needs a multiple of 4
    if enumerable and space_count:
        n_gen = math.ceil(C.AUTO_COVERAGE * space_count / pop)
        n_gen = max(C.AUTO_GEN_MIN, min(C.AUTO_GEN_MAX, n_gen))
    else:
        n_gen = C.AUTO_GEN_MAX
    return pop, n_gen


# ==========
# Result assembly & population hygiene
# ==========

def _design_key(ind, varspec: list[VarSpec]) -> tuple:
    return tuple(decode(ind, varspec).values())


def _build_pareto_result(pop, varspec, fixed_values, targets, extra: dict) -> dict:
    """Extract the feasible Pareto front from an evaluated population and shape
    the result dict shared by run() and run_exhaustive()."""
    matched = bool(fixed_values.get("match_insulation_to_section"))
    front = tools.sortNondominated(pop, k=len(pop), first_front_only=True)[0]
    pareto = []
    n_infeasible = 0
    seen = set()
    for ind in front:
        objs = _display_objectives(ind)
        if objs["U_total"] >= 1e5 or objs["EC"] >= 1e5:
            n_infeasible += 1
            continue
        key = _design_key(ind, varspec)
        if key in seen:
            continue  # NSGA-II can keep identical clones in one front
        seen.add(key)
        variables = decode(ind, varspec)
        if matched:
            variables["sfs_insulation_depth"] = DEPTH_M_BY_ROW[int(variables["section_row"])]
        pareto.append({"variables": variables, "objectives": objs})
    pareto.sort(key=lambda d: d["objectives"]["U_total"])

    result_fixed = dict(fixed_values)
    if matched:
        result_fixed["match_insulation_to_section"] = False
        result_fixed.pop("sfs_insulation_depth", None)

    print(f"Pareto front size: {len(pareto)} feasible ({n_infeasible} infeasible excluded)")
    for i, d in enumerate(pareto[:10]):
        print(f"[{i}] objectives={d['objectives']}, x={d['variables']}")

    result = {
        "variables": [v.key for v in varspec] + (["sfs_insulation_depth"] if matched else []),
        "fixed_values": result_fixed,
        "targets": targets,
        "pareto": pareto,
        "n_infeasible": n_infeasible,
    }
    result.update(extra)
    return result


def dedup_population(pop, *, make_individual, full_repair, evaluate_map,
                     varspec, max_tries=20) -> int:
    """Replace exact-duplicate designs (same decoded vector) with fresh random
    individuals so the population keeps real diversity instead of filling with
    converged clones. Replacements are evaluated in place. Returns how many were
    replaced. The caller must re-run selection afterwards to restore crowding
    distances on the new members."""
    seen = set()
    fresh, slots = [], []
    for i, ind in enumerate(pop):
        key = _design_key(ind, varspec)
        if key not in seen:
            seen.add(key)
            continue
        new = None
        for _ in range(max_tries):
            cand = full_repair(make_individual())
            k = _design_key(cand, varspec)
            if k not in seen:
                new, key = cand, k
                break
        if new is None:
            seen.add(key)  # space is locally exhausted; keep the duplicate
            continue
        seen.add(key)
        fresh.append(new)
        slots.append(i)
    if fresh:
        for ind, (fit, iutil) in zip(fresh, evaluate_map(fresh)):
            ind.fitness.values = fit
            ind.i_util = iutil
        for slot, ind in zip(slots, fresh):
            pop[slot] = ind
    return len(fresh)


# ==========
# MAIN LOOP
# ==========

def run(config: Optional[FacadeConfig] = None, log_path: str = "ga_log.csv",
        progress=None, should_stop=None) -> dict:
    """Run the NSGA-II optimisation for the config's ranged parameters.

    config: defaults to the historic 8-variable optimisation.
    progress: optional callback(gen, n_gen, front_size) — fires every
        generation (front_size refreshes only on logged generations).
    should_stop: optional callable() -> bool checked at the top of each
        generation; True stops the run early, returning the partial front.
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
    targets = config.resolved_targets()

    space_count, enumerable = estimate_design_space(varspec, fixed_values)
    print(f"Design space: "
          f"{space_count if enumerable else 'unbounded (stepless continuous variable)'}"
          f" design(s)")

    # A small, fully-enumerable space is better brute-forced (guaranteed-optimal,
    # duplicate-free). Pinning pop_size/n_gen is taken as "I want the GA".
    user_pinned = "pop_size" in config.ga or "n_gen" in config.ga
    if (enumerable and space_count is not None
            and space_count <= C.BRUTE_FORCE_MAX and not user_pinned):
        return run_exhaustive(config, varspec, fixed_values, targets, space_count,
                              log_path=log_path, progress=progress,
                              should_stop=should_stop)

    seed = config.ga.get("seed", C.SEED)
    auto_pop, auto_gen = auto_size(space_count, len(varspec), enumerable)
    n_gen = config.ga.get("n_gen", auto_gen)
    pop_size = config.ga.get("pop_size", auto_pop)
    pop_size = max(4, (pop_size + 3) // 4 * 4)  # selTournamentDCD needs a multiple of 4
    log_every = config.ga.get("log_every", 10)
    print(f"GA strategy: pop_size={pop_size}, n_gen={n_gen}")
    random.seed(seed)

    # Serial paths (init/repair/logging) use the same globals as the workers
    _init_worker(fixed_values, varspec, targets)
    toolbox = make_toolbox(varspec)
    cross_repair = make_cross_repair(varspec, fixed_values)  # parent-side only

    def full_repair(ind):
        repair(ind, varspec)
        if cross_repair is not None:
            cross_repair(ind)
        return ind

    def evaluate_map(inds):
        return list(toolbox.map(toolbox.evaluate, inds))

    if os.path.exists(log_path):
        os.remove(log_path)
    meta_path = os.path.splitext(log_path)[0] + ".meta.json"
    with open(meta_path, "w") as f:
        json.dump({
            "variables": [v.key for v in varspec],
            "fixed_values": fixed_values,
            "objectives": OBJECTIVE_NAMES,
            "targets": targets,
            "strategy": "ga", "space_count": space_count,
            "seed": seed, "pop_size": pop_size, "n_gen": n_gen,
        }, f, indent=2)

    pool = ProcessPoolExecutor(initializer=_init_worker,
                               initargs=(fixed_values, varspec, targets))
    toolbox.register("map", lambda f, it: list(pool.map(f, it)))

    # Initial population
    pop = toolbox.population(n=pop_size)
    for ind in pop:
        full_repair(ind)

    fitnesses = list(toolbox.map(toolbox.evaluate, pop))
    for ind, (fit, iutil) in zip(pop, fitnesses):
        ind.fitness.values = fit
        ind.i_util = iutil

    # Seed the population with distinct designs from the start
    dedup_population(pop, make_individual=toolbox.individual, full_repair=full_repair,
                     evaluate_map=evaluate_map, varspec=varspec)

    # The crowding-distance sorting must be applied before the main loop
    pop = toolbox.select(pop, len(pop))

    stopped_early = False
    n_gen_completed = 0
    front_size = None
    for gen in range(1, n_gen + 1):
        if should_stop is not None and should_stop():
            stopped_early = True
            break
        # Variation
        offspring = tools.selTournamentDCD(pop, len(pop))
        offspring = [toolbox.clone(ind) for ind in offspring]

        for i in range(0, len(offspring), 2):
            if random.random() < C.CXPB and i + 1 < len(offspring):
                toolbox.mate(offspring[i], offspring[i + 1])
            toolbox.mutate(offspring[i])
            toolbox.mutate(offspring[i + 1] if i + 1 < len(offspring) else offspring[i])
            full_repair(offspring[i])
            if i + 1 < len(offspring):
                full_repair(offspring[i + 1])

            del offspring[i].fitness.values
            if i + 1 < len(offspring):
                del offspring[i + 1].fitness.values

        invalid = [ind for ind in offspring if not ind.fitness.valid]
        fitnesses = toolbox.map(toolbox.evaluate, invalid)
        for ind, (fit, iutil) in zip(invalid, fitnesses):
            ind.fitness.values = fit
            ind.i_util = iutil

        # Log before selection so dominated individuals are visible in the CSV
        if gen % log_every == 0:
            combined = pop + offspring
            fronts = tools.sortNondominated(combined, k=len(combined))
            front_size = len(fronts[0])
            print(f"Gen {gen}: Pareto front size = {front_size} / {len(combined)}")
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
                    objs = _display_objectives(ind)
                    writer.writerow([gen, rank_map[id(ind)]]
                                    + [dec[v.key] for v in varspec]
                                    + [objs[name] for name in OBJECTIVE_NAMES])

        pop = toolbox.select(pop + offspring, pop_size)
        # Replace converged clones with fresh designs, then re-select so the new
        # members get crowding distances for the next tournament.
        if dedup_population(pop, make_individual=toolbox.individual,
                            full_repair=full_repair, evaluate_map=evaluate_map,
                            varspec=varspec):
            pop = toolbox.select(pop, len(pop))
        n_gen_completed = gen
        if progress is not None:
            progress(gen, n_gen, front_size)

    pool.shutdown(wait=True)

    # Extract the Pareto front, excluding penalty-sentinel (infeasible) designs
    return _build_pareto_result(pop, varspec, fixed_values, targets, extra={
        "status": "optimised",
        "strategy": "ga",
        "space_count": space_count,
        "n_gen": n_gen,
        "n_gen_completed": n_gen_completed,
        "stopped_early": stopped_early,
        "pop_size": pop_size,
        "seed": seed,
        "log_path": os.path.abspath(log_path),
    })


def run_exhaustive(config: FacadeConfig, varspec: list[VarSpec], fixed_values: dict,
                   targets: dict, space_count: int, log_path: str = "ga_log.csv",
                   progress=None, should_stop=None) -> dict:
    """Evaluate every design in a small, fully-enumerable space and rank by
    non-dominated sorting — guaranteed-optimal and duplicate-free. Writes the
    same CSV log + meta.json as run() so the /results endpoint can read it.
    Called by run() when estimate_design_space() is at/below C.BRUTE_FORCE_MAX."""
    multiprocessing.freeze_support()
    _init_worker(fixed_values, varspec, targets)
    cross_repair = make_cross_repair(varspec, fixed_values)

    if os.path.exists(log_path):
        os.remove(log_path)
    meta_path = os.path.splitext(log_path)[0] + ".meta.json"
    with open(meta_path, "w") as f:
        json.dump({
            "variables": [v.key for v in varspec],
            "fixed_values": fixed_values,
            "objectives": OBJECTIVE_NAMES,
            "targets": targets,
            "strategy": "exhaustive", "space_count": space_count,
            "seed": None, "pop_size": None, "n_gen": None,
        }, f, indent=2)

    designs = list(enumerate_designs(varspec, cross_repair))
    n_designs = len(designs)
    print(f"Exhaustive search: evaluating {n_designs} distinct design(s)")

    pool = ProcessPoolExecutor(initializer=_init_worker,
                               initargs=(fixed_values, varspec, targets))
    stopped_early = False
    evaluated = []
    try:
        for i, (ind, (fit, iutil)) in enumerate(
                zip(designs, pool.map(_evaluate_individual, designs)), start=1):
            ind.fitness.values = fit
            ind.i_util = iutil
            evaluated.append(ind)
            if progress is not None and (i % 256 == 0 or i == n_designs):
                progress(i, n_designs, None)
            if should_stop is not None and should_stop():
                stopped_early = True
                break
    finally:
        pool.shutdown(wait=True)

    # Rank everything for the CSV log (one "generation", mirrors the GA format).
    fronts = tools.sortNondominated(evaluated, k=len(evaluated)) if evaluated else []
    front_size = len(fronts[0]) if fronts else 0
    rank_map = {id(ind): rank for rank, front in enumerate(fronts, start=1)
                for ind in front}
    with open(log_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["gen", "rank"] + [v.key for v in varspec] + OBJECTIVE_NAMES)
        for ind in evaluated:
            dec = decode(ind, varspec)
            objs = _display_objectives(ind)
            writer.writerow([1, rank_map[id(ind)]]
                            + [dec[v.key] for v in varspec]
                            + [objs[name] for name in OBJECTIVE_NAMES])
    if progress is not None:
        progress(1, 1, front_size)

    return _build_pareto_result(evaluated, varspec, fixed_values, targets, extra={
        "status": "enumerated",
        "strategy": "exhaustive",
        "space_count": space_count,
        "n_designs": n_designs,
        "n_evaluated": len(evaluated),
        "stopped_early": stopped_early,
        "n_gen": None,
        "pop_size": None,
        "seed": None,
        "log_path": os.path.abspath(log_path),
    })


if __name__ == "__main__":
    run()
