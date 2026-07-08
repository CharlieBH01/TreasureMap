"""Single source of truth for every configurable facade parameter.

Each parameter is described by a ParamSpec. The frontend builds its form from
this registry (GET /api/parameters/), FacadeConfig validates against it, and
the GA derives its variable spec from whichever parameters the user set as a
range. Defaults reproduce the values previously hardcoded in GA.evaluate().

The first eight entries are the default GA design variables — keep their
order; default_ga_config() ranges exactly these. (Historic note: slot 2 was
n_studs_hor; oversailing walls are now specified by stud spacing instead, so
the seeded historic run is no longer bit-reproducible.)
"""
from dataclasses import dataclass, field
from typing import Optional

from models.structural import _CLADDING_500, _CLADDING_360
from models.geometry import SUPPORT_CONDITIONS
from configurator.sections import SECTION_ROWS, SECTION_LABELS
from configurator.mullion_sections import (
    ALU_SECTION_ROWS, ALU_SECTION_LABELS, ADDON_SECTION_ROWS, ADDON_SECTION_LABELS,
)


@dataclass(frozen=True)
class ParamSpec:
    key: str
    label: str
    vtype: str                       # 'int' | 'discrete' | 'continuous' | 'categorical'
    default: object
    units: str
    lo: Optional[float] = None
    hi: Optional[float] = None
    choices: Optional[tuple] = None  # discrete numeric set OR categorical strings
    choice_labels: Optional[tuple] = None  # display labels parallel to choices
    rangeable: bool = True           # categorical -> False
    optional: bool = False           # value may be None (e.g. sfs_h_sfs when oversail)
    step: Optional[float] = None     # manufacturer's grid step for a continuous param;
                                     # makes it enumerable + lets the GA snap out near-dups
    group: str = "general"


CLADDING_TYPES = tuple(sorted(_CLADDING_500 | _CLADDING_360))
# 50–300 mm in 5 mm increments (i/1000 gives doubles identical to JSON-parsed
# values, so discrete membership validation stays exact). The upper end exists
# so insulation matched to the deepest profiles (up to 300 mm) validates; the
# UI live-caps the input to the selected section's depth.
INSULATION_VALUES = tuple(i / 1000 for i in range(50, 305, 5))

PARAMETERS: list[ParamSpec] = [
    # --- GA design variables (first 8 — order matters for default_ga_config) -
    # Fixed mode: pick an actual catalogue profile (depth × flange × gauge).
    # Range mode: the user enters a depth range; the frontend converts it to
    # the set of catalogue rows whose depth falls inside it.
    ParamSpec("section_row", "Kingspan C-section (d × fw × g, mm)", "discrete", 12, "-",
              lo=min(SECTION_ROWS), hi=max(SECTION_ROWS),
              choices=SECTION_ROWS, choice_labels=SECTION_LABELS, group="sfs"),
    ParamSpec("sfs_insulation_depth", "SFS insulation depth (5 mm steps)", "discrete", 0.10, "m",
              lo=min(INSULATION_VALUES), hi=max(INSULATION_VALUES),
              choices=INSULATION_VALUES, group="sfs"),
    # Oversailing walls are specified by stud spacing (this param); infill
    # walls by stud count (n_studs_hor, further down). Default 0.875 m
    # reproduces the historic 3-stud / 3.5 m wall exactly.
    # Spacings carry a 5 mm manufacturer's step: it makes them enumerable for the
    # brute-force path and lets the GA snap genes to the grid so near-duplicates
    # collapse (see GA.repair / dedup_population).
    ParamSpec("stud_spacing_vert", "Horizontal stud spacing (vertical)", "continuous", 0.875, "m",
              lo=0.3, hi=2.0, step=0.005, group="sfs"),
    ParamSpec("sfs_spacing_hor", "SFS stud spacing (horizontal)", "continuous", 0.4, "m",
              lo=0.1, hi=0.6, step=0.005, group="sfs"),
    ParamSpec("fixing_spacing_hor", "Cladding fixing spacing (horizontal)", "continuous", 0.6, "m",
              lo=0.3, hi=1.5, step=0.005, group="fixings"),
    ParamSpec("fixing_spacing_vert", "Cladding fixing spacing (vertical)", "continuous", 0.6, "m",
              lo=0.3, hi=1.5, step=0.005, group="fixings"),
    ParamSpec("bracket_spacing_vert", "Rainscreen bracket spacing (vertical)", "continuous", 0.6, "m",
              lo=0.3, hi=1.5, step=0.005, group="brackets"),
    ParamSpec("bracket_spacing_hor", "Rainscreen bracket spacing (horizontal)", "continuous", 0.6, "m",
              lo=0.3, hi=1.5, step=0.005, group="brackets"),

    # --- Geometry & loading (previously hardcoded in GA.evaluate) ------------
    ParamSpec("wall_height", "Wall height (storey)", "continuous", 3.5, "m",
              lo=2.0, hi=6.0, group="geometry"),
    ParamSpec("wind_load", "Wind load", "continuous", 1500.0, "Pa",
              lo=100.0, hi=5000.0, group="loading"),

    # --- Slab thermal bridge --------------------------------------------------
    ParamSpec("slab_L", "Slab length", "continuous", 1.0, "m",
              lo=0.1, hi=3.0, group="slab"),
    ParamSpec("slab_thermal_bridge", "Slab linear thermal bridge (psi)", "continuous", 0.026, "W/mK",
              lo=0.001, hi=0.5, group="slab"),

    # --- Cladding fixings -----------------------------------------------------
    ParamSpec("fixing_conductivity", "Fixing conductivity", "continuous", 17.0, "W/mK",
              lo=0.1, hi=100.0, group="fixings"),
    ParamSpec("fixing_diameter", "Fixing diameter", "continuous", 0.005, "m",
              lo=0.001, hi=0.02, group="fixings"),

    # --- Rainscreen brackets --------------------------------------------------
    ParamSpec("bracket_chi_b", "Bracket point thermal bridge (chi)", "continuous", 0.028, "W/K",
              lo=0.001, hi=0.5, group="brackets"),

    # --- Steel material -------------------------------------------------------
    # (Young's modulus and density are hardcoded in assembly.py — standard
    # structural steel, not user-configurable.)
    ParamSpec("steel_conductivity", "Steel conductivity", "continuous", 50.0, "W/mK",
              lo=10.0, hi=80.0, group="materials"),
    ParamSpec("steel_CO2", "Steel embodied carbon factor (A1-3)", "continuous", 2.91, "kgCO2e/kg",
              lo=0.1, hi=10.0, group="materials"),
    ParamSpec("alu_CO2", "Aluminium embodied carbon factor (A1-3)", "continuous", 8.0, "kgCO2e/kg",
              lo=0.1, hi=30.0, group="materials"),

    # --- SFS insulation -------------------------------------------------------
    ParamSpec("sfs_insulation_conductivity", "SFS insulation conductivity", "continuous", 0.035, "W/mK",
              lo=0.02, hi=0.06, group="sfs"),

    # --- Wall build-up layers (external to internal) -------------------------
    ParamSpec("bu_insul_thickness", "Build-up: insulation thickness", "continuous", 0.3, "m",
              lo=0.01, hi=0.5, group="buildup"),
    ParamSpec("bu_insul_cond", "Build-up: insulation conductivity", "continuous", 0.035, "W/mK",
              lo=0.02, hi=0.06, group="buildup"),
    ParamSpec("bu_sheath_thickness", "Build-up: external sheathing thickness", "continuous", 0.0125, "m",
              lo=0.006, hi=0.05, group="buildup"),
    ParamSpec("bu_sheath_cond", "Build-up: external sheathing conductivity", "continuous", 0.187, "W/mK",
              lo=0.05, hi=1.0, group="buildup"),
    ParamSpec("bu_aircav_thickness", "Build-up: internal air cavity thickness", "continuous", 0.05, "m",
              lo=0.01, hi=0.2, group="buildup"),
    ParamSpec("bu_aircav_resistance", "Build-up: internal air cavity resistance", "continuous", 0.13, "m²K/W",
              lo=0.01, hi=0.5, group="buildup"),
    ParamSpec("bu_plaster_thickness", "Build-up: plasterboard thickness", "continuous", 0.015, "m",
              lo=0.0095, hi=0.05, group="buildup"),
    ParamSpec("bu_plaster_cond", "Build-up: plasterboard conductivity", "continuous", 0.25, "W/mK",
              lo=0.1, hi=0.5, group="buildup"),

    # --- Surface resistances (flagged 'review this' in the model) ------------
    ParamSpec("r_si", "Internal surface resistance", "continuous", 0.13, "m²K/W",
              lo=0.04, hi=0.25, group="buildup"),
    ParamSpec("r_se", "External surface resistance", "continuous", 0.13, "m²K/W",
              lo=0.01, hi=0.25, group="buildup"),

    # --- General information (fixed-or-choice, never GA variables) -----------
    # Selects which façade physics build_facade() assembles. Drives which group
    # of parameters the frontend shows (see facade_types.FACADE_TYPES).
    ParamSpec("facade_type", "Façade type", "categorical", "rainscreen", "-",
              choices=("rainscreen", "stick"),
              choice_labels=("Rainscreen", "Stick-system curtain wall"),
              rangeable=False, group="general"),
    ParamSpec("cladding_type", "Cladding type", "categorical",
              "Ceramic Open Jointed Rainscreen", "-",
              choices=CLADDING_TYPES, rangeable=False, group="general"),
    ParamSpec("backing_type", "Backing type", "categorical", "SFS", "-",
              choices=("SFS",), rangeable=False, group="general"),

    # --- SFS scenario inputs --------------------------------------------------
    ParamSpec("sfs_location", "SFS location", "categorical", "oversail", "-",
              choices=("oversail", "infill"), rangeable=False, group="sfs"),
    ParamSpec("n_studs_hor", "Number of horizontal studs", "int", 3, "-",
              lo=1, hi=6, group="sfs"),
    ParamSpec("sfs_h_sfs", "SFS height (required if infill)", "continuous", None, "m",
              lo=0.5, hi=6.0, rangeable=False, optional=True, group="sfs"),
    # Only meaningful when the C-section is ranged: the GA then derives the
    # insulation depth from each candidate profile's depth
    ParamSpec("match_insulation_to_section", "Match insulation depth to profile depth",
              "bool", False, "-", rangeable=False, group="sfs"),

    # --- Stick-system curtain wall (façade_type = "stick") -------------------
    # Construction type is chosen once for the whole wall (proprietary aluminium
    # profile or steel add-on/RHS); the matching catalogue applies to both the
    # mullion and the transom. The mullion's *_section_row is the stick GA
    # design variable (mirrors section_row); the unused construction's row is
    # present-but-inert. Mullion span = wall_height.
    ParamSpec("mullion_construction_type", "Mullion construction", "categorical",
              "aluminium_profile", "-",
              choices=("aluminium_profile", "add_on"),
              choice_labels=("Aluminium profile", "Add-on construction (steel RHS)"),
              rangeable=False, group="mullions"),
    ParamSpec("mullion_alu_section_row", "Aluminium mullion profile", "discrete",
              ALU_SECTION_ROWS[0], "-",
              lo=min(ALU_SECTION_ROWS), hi=max(ALU_SECTION_ROWS),
              choices=ALU_SECTION_ROWS, choice_labels=ALU_SECTION_LABELS, group="mullions"),
    ParamSpec("mullion_rhs_section_row", "RHS mullion section", "discrete",
              ADDON_SECTION_ROWS[0], "-",
              lo=min(ADDON_SECTION_ROWS), hi=max(ADDON_SECTION_ROWS),
              choices=ADDON_SECTION_ROWS, choice_labels=ADDON_SECTION_LABELS, group="mullions"),
    ParamSpec("mullion_support_condition", "Mullion support condition", "categorical",
              "pinned_sliding", "-",
              choices=SUPPORT_CONDITIONS, rangeable=False, group="mullions"),
    ParamSpec("mullion_bay_a", "Bay width (one side)", "continuous", 1.5, "m",
              lo=0.3, hi=6.0, step=0.005, group="mullions"),
    ParamSpec("mullion_bay_b", "Bay width (other side)", "continuous", 1.5, "m",
              lo=0.3, hi=6.0, step=0.005, group="mullions"),
    # Transom section (its own, independent of the mullion). The transom is
    # modelled but not yet load-checked or counted in EC, so these are inert for
    # the objectives today — they become live design variables when the transom
    # check lands. Keep fixed/defaulted for now.
    ParamSpec("transom_alu_section_row", "Aluminium transom profile", "discrete",
              ALU_SECTION_ROWS[0], "-",
              lo=min(ALU_SECTION_ROWS), hi=max(ALU_SECTION_ROWS),
              choices=ALU_SECTION_ROWS, choice_labels=ALU_SECTION_LABELS, group="mullions"),
    ParamSpec("transom_rhs_section_row", "RHS transom section", "discrete",
              ADDON_SECTION_ROWS[0], "-",
              lo=min(ADDON_SECTION_ROWS), hi=max(ADDON_SECTION_ROWS),
              choices=ADDON_SECTION_ROWS, choice_labels=ADDON_SECTION_LABELS, group="mullions"),
]

BY_KEY: dict[str, ParamSpec] = {p.key: p for p in PARAMETERS}

# The default GA design variables (first 8 registry entries)
GA_VARIABLE_KEYS = [p.key for p in PARAMETERS[:8]]

# Build-up presented as a layer table (exterior to interior). The SFS pseudo-
# row marks where the steel frame sits physically; its inputs live in the SFS
# group. Surface rows have no thickness.
BUILDUP_LAYERS: list[dict] = [
    {"kind": "surface", "label": "External surface resistance",
     "value_key": "r_se", "value_kind": "resistance"},
    {"kind": "layer", "label": "Insulation (external)",
     "thickness_key": "bu_insul_thickness", "value_key": "bu_insul_cond",
     "value_kind": "conductivity"},
    {"kind": "layer", "label": "External sheathing",
     "thickness_key": "bu_sheath_thickness", "value_key": "bu_sheath_cond",
     "value_kind": "conductivity"},
    {"kind": "pseudo", "label": "SFS (steel frame + insulation)",
     "note": "defined in the SFS section below"},
    {"kind": "layer", "label": "Internal air cavity",
     "thickness_key": "bu_aircav_thickness", "value_key": "bu_aircav_resistance",
     "value_kind": "resistance"},
    {"kind": "layer", "label": "Plasterboard",
     "thickness_key": "bu_plaster_thickness", "value_key": "bu_plaster_cond",
     "value_kind": "conductivity"},
    {"kind": "surface", "label": "Internal surface resistance",
     "value_key": "r_si", "value_kind": "resistance"},
]

# Registry drift guard: every key referenced by the layer table must exist
for _row in BUILDUP_LAYERS:
    for _k in ("thickness_key", "value_key"):
        if _row.get(_k) is not None and _k in _row:
            assert _row[_k] in BY_KEY, f"BUILDUP_LAYERS references unknown parameter '{_row[_k]}'"


class ConfigError(ValueError):
    """A user-supplied configuration value failed validation."""


def get_spec(key: str) -> ParamSpec:
    try:
        return BY_KEY[key]
    except KeyError:
        raise ConfigError(f"Unknown parameter '{key}'. Known parameters: {sorted(BY_KEY)}")


def default_values() -> dict:
    """Complete {key: default scalar} dict (the all-fixed default design)."""
    return {p.key: p.default for p in PARAMETERS}


def validate_value(spec: ParamSpec, value) -> object:
    """Validate (and normalise) a fixed scalar against its spec. Returns the
    normalised value or raises ConfigError."""
    if value is None:
        if spec.optional:
            return None
        raise ConfigError(f"'{spec.key}' must not be null")
    if spec.vtype == "categorical":
        if value not in spec.choices:
            raise ConfigError(f"'{spec.key}' must be one of {spec.choices}, got {value!r}")
        return value
    if spec.vtype == "bool":
        if not isinstance(value, bool):
            raise ConfigError(f"'{spec.key}' must be true or false, got {value!r}")
        return value
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ConfigError(f"'{spec.key}' must be a number, got {value!r}")
    if spec.vtype == "int":
        if float(value) != int(value):
            raise ConfigError(f"'{spec.key}' must be an integer, got {value!r}")
        value = int(value)
    if spec.vtype == "discrete" and value not in spec.choices:
        raise ConfigError(f"'{spec.key}' must be one of {spec.choices}, got {value!r}")
    if spec.lo is not None and value < spec.lo:
        raise ConfigError(f"'{spec.key}' must be >= {spec.lo}, got {value!r}")
    if spec.hi is not None and value > spec.hi:
        raise ConfigError(f"'{spec.key}' must be <= {spec.hi}, got {value!r}")
    return value
