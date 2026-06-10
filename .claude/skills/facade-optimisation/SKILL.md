---
name: facade-optimisation
description: >-
  Work on the TreasureMap façade-optimisation codebase — a multi-objective
  optimiser that searches façade designs for the best trade-off across several
  competing objectives. Use when adding or changing objectives, design
  variables, constraints, façade types, geometry/material models, or the
  physics calculations (thermal, structural, embodied carbon, or others added
  later); and when running, tuning, or visualising the genetic algorithm (DEAP
  NSGA-II) or interpreting ga_log.csv / Pareto-front results. Covers the model →
  calc → evaluate → visualise pipeline and the conventions that hold as the set
  of objectives, variables, and façade types grows.
---

# TreasureMap — façade optimisation

## What this project does

TreasureMap searches a **façade design space** for configurations that are
simultaneously good across several **competing objectives**, returning a
**Pareto front** — the set of designs where no objective can be improved without
worsening another. There is no single "best" answer; the optimiser hands the
engineer the trade-off surface.

The set of objectives, design variables, and façade types is **expected to
grow**. Treat the specifics below as the *current* configuration, not fixed
definitions — the value of this skill is the patterns that survive those
changes.

### Current configuration (a snapshot, expected to change)

- **Façade type:** Steel Frame System (SFS) rainscreen.
- **Objectives** (all minimised):

  | Objective | Symbol | Units | Computed by |
  |-----------|--------|-------|-------------|
  | Thermal transmittance | `U_total` | W/m²K | `RainscreenSFS.U_total` → `models/ThermalCalcs.py` |
  | Structural utilisation | `I_Util` | ratio (≤1 = pass) | `models/structural.py::calcUtilisation_SFS` |
  | Embodied carbon | `EC` | kgCO₂e/m² | `models/sustainability.py::calcEC_Facade` |

- **Design variables:** defined entirely in `GeneticAlgorithms/GA.py` via
  `BOUNDS` and `VAR_TYPES` (currently 8). These are **user-defined and change
  often** — read them from the source, don't assume a fixed list or bounds.

> Bayesian optimisation (`optimisation/bayesian.py`) is **not in use** for now —
> treat it as a parked sandbox, not part of the active pipeline.

## Architecture / data flow

```
design vector (N floats)
   └─► repair()                 # GA.py: clamp to BOUNDS, snap discrete/int genes
        └─► evaluate()          # GA.py: builds the domain object graph, then…
             ├─ Geometries2.py  # dataclasses: Material, Layer, BuildUp, SFS,
             │                  #   Profile_C, Fixing(+Arrangement), Bracket(+Arr), Facade
             ├─ structural.py   # section lookup (Kingspan CSV) + deflection utilisation
             ├─ ThermalCalcs.py # R-values → U_centre → ΔU (slab/fixings/brackets) → U_total
             └─ sustainability.py # steel + insulation mass → embodied carbon
        └─► returns negated objective tuple   # see "Sign convention"
   └─► ga_log.csv  ──►  visualise.py   # scatter of objectives, slider scrubs generations
```

Two layers, deliberately separated:

1. **Domain model** (`models/Geometries2.py`) — `@dataclass`es describing the
   physical façade. The central object is `Facade`, which aggregates the wall
   `BuildUp` (+ its backing frame), `Slab`, `FixingArrangement`, and
   `BracketArrangement`. Calc modules read this graph and write results back onto
   `field(init=False)` attributes (e.g. `facade.U_total`).
2. **Optimiser** (`GeneticAlgorithms/GA.py`) — DEAP NSGA-II. Knows only about a
   numeric design vector and an objective tuple; everything façade-specific lives
   in `evaluate()`, which maps the vector onto a domain object graph and calls the
   calc modules.

Keeping that boundary clean is what lets objectives, variables, and façade types
change without rewriting the optimiser.

## Conventions — read before editing

- **SI base units everywhere.** metres, Pascals (N/m²), W/m²K, m⁴, kg. Source
  data in other units (e.g. the Kingspan CSV in mm/cm⁴) is converted at the I/O
  boundary (`structural.py::initiateData`). Keep conversions there; don't let
  mixed units leak into the model.
- **Sign convention (critical).** DEAP `selNSGA2` *maximises* and fitness
  `weights` are positive, so `evaluate()` returns each objective **negated**
  (because the real objectives are all things we want *small*). `ga_log.csv`
  stores the **raw positive** values — the writer flips the sign back with
  `[-v for v in ind.fitness.values]`. Any new objective must be negated in
  `evaluate()` and logged positive.
- **Feasibility via penalty, not rejection.** `evaluate_with_constraints()`
  returns a large-negative sentinel tuple (`-1e6, …`) for designs breaching the
  `LIMIT_*` thresholds; the visualiser filters these rows out. `repair()` clamps
  genes into bounds and snaps discrete/int genes. (`is_feasible()` is currently a
  placeholder returning `True`.)
- **Domain models derive in `__post_init__`.** Resistances, web fractions,
  areas, densities, etc. are computed from inputs inside the dataclasses — set
  inputs, read derived values, and don't re-derive what a dataclass already does.
- **Physics methods are standards-based and cited in docstrings.** Thermal =
  BRE Digest 465 / ISO 6946 combined method (bridged layers + point/linear ΔU
  bridges). Structural = the SFS stud-calculator spreadsheet (deflection-governed
  `δ = 5wL⁴/384EI`, limit `h_wall / divisor`). Preserve the formulae and source
  references when refactoring.

## Extending the project

### Add or change an objective
1. Compute the raw (positive, minimise-sense) value in `evaluate()`.
2. **Negate** it in the returned tuple.
3. Extend the `creator.create("FitnessObjective", base.Fitness, weights=…)`
   tuple to match the new arity (one positive weight per objective).
4. Add a matching `LIMIT_*` threshold + branch in
   `evaluate_with_constraints()` if it's also a feasibility constraint.
5. Extend the `ga_log.csv` header and the visualiser's axes/filters.

### Add or change design variables
Variables are **user-defined** in `GA.py`. Keep these in sync, or the search
silently corrupts:
- `N_VARS`, `BOUNDS`, `VAR_TYPES` (and any discrete value set like
  `INSULATION_VALUES`).
- The three gene-type handlers: `init_var`, `mutMixed`, `repair` — each branches
  on `'int'` / `'discrete'` / `'continuous'`.
- The `ind[i]` → domain-object wiring inside `evaluate()`.

### Add a new façade type
The optimiser is type-agnostic; the façade type lives in how `evaluate()`
assembles the domain graph and which calc functions it calls. To add one:
build the appropriate `Facade`/`BuildUp` composition for the new type in
`evaluate()` (or factor that assembly into a helper), and ensure each objective's
calc supports it. Reuse the existing dataclasses where the geometry overlaps.

### Add a material or section
- Materials: `Material(name, conductivity=…, E=…, density=…, CO2=…)`. Only set
  the fields a calc needs (thermal→conductivity, structural→E, carbon→density+CO2).
- Sections: add a row to `data/Kingspan_C_sections.csv` (loaded once and cached
  in `structural.py::_load_kingspan_data`); look up by row index
  (`lookupSectionRow`) or reference string (`lookupSectionName`).

## Common tasks

### Run the GA
```powershell
python main.py        # from the TreasureMap directory; calls GA.run()
```
Overwrites `ga_log.csv`, evaluates in parallel via `ProcessPoolExecutor`, and
seeds RNG for reproducibility. `POP_SIZE` / `N_GEN` are tuning knobs at the top
of `GA.py` — a full run is long, so reduce `N_GEN` for smoke tests.

### Watch a run live
```powershell
python GeneticAlgorithms/visualise.py             # reads ./ga_log.csv
python GeneticAlgorithms/visualise.py <path.csv>
```
Scatter of the objective values (Pareto front highlighted vs dominated); slider
scrubs generations; the **Reload CSV** button re-reads the file mid-run. Note the
plot currently assumes three objectives — update it alongside any change to the
objective count.

## Gotchas

- `ga_log.csv` is overwritten on every run — copy it before a run you want to keep.
- Changing the objective count touches several places at once: `evaluate()`, the
  fitness `weights`, the `LIMIT_*`/penalty logic, the CSV header, and the
  visualiser. Update them together.
- Discrete/int genes rely on `repair()` snapping after SBX crossover interpolates
  them continuously; skipping the snap produces invalid designs.
- Several values are flagged as placeholders / `review this` in the calc modules
  (surface resistances, slab thermal bridge, fixed thicknesses in the static
  `BuildUp`, etc.). Confirm with the author before treating any as final
  engineering values.
