"""Single source of truth for every configurable facade parameter.

Each parameter is described by a ParamSpec. The frontend builds its form from
this registry (GET /api/parameters/), FacadeConfig validates against it, and
the GA derives its variable spec from whichever parameters the user set as a
range. Defaults reproduce the values previously hardcoded in GA.evaluate().

The first eight entries are the historic GA design variables x0..x7 — keep
their order, so default_ga_config() reproduces the original optimisation.
"""
from dataclasses import dataclass, field
from typing import Optional

from models.structural import _CLADDING_500, _CLADDING_360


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
    rangeable: bool = True           # categorical -> False
    optional: bool = False           # value may be None (e.g. sfs_h_sfs when oversail)
    group: str = "general"


CLADDING_TYPES = tuple(sorted(_CLADDING_500 | _CLADDING_360))
INSULATION_VALUES = (0.05, 0.075, 0.10, 0.125, 0.15)  # manufacturer slab sizes (m)

PARAMETERS: list[ParamSpec] = [
    # --- Historic GA design variables (x0..x7 — order matters) ---------------
    ParamSpec("section_row", "Kingspan C-section (catalogue row)", "int", 12, "-",
              lo=1, hi=25, group="sfs"),
    ParamSpec("sfs_insulation_depth", "SFS insulation depth", "discrete", 0.10, "m",
              lo=min(INSULATION_VALUES), hi=max(INSULATION_VALUES),
              choices=INSULATION_VALUES, group="sfs"),
    ParamSpec("n_studs_hor", "Number of horizontal studs", "int", 3, "-",
              lo=1, hi=6, group="sfs"),
    ParamSpec("sfs_spacing_hor", "SFS stud spacing (horizontal)", "continuous", 0.4, "m",
              lo=0.1, hi=0.6, group="sfs"),
    ParamSpec("fixing_spacing_hor", "Cladding fixing spacing (horizontal)", "continuous", 0.6, "m",
              lo=0.3, hi=1.5, group="fixings"),
    ParamSpec("fixing_spacing_vert", "Cladding fixing spacing (vertical)", "continuous", 0.6, "m",
              lo=0.3, hi=1.5, group="fixings"),
    ParamSpec("bracket_spacing_vert", "Rainscreen bracket spacing (vertical)", "continuous", 0.6, "m",
              lo=0.3, hi=1.5, group="brackets"),
    ParamSpec("bracket_spacing_hor", "Rainscreen bracket spacing (horizontal)", "continuous", 0.6, "m",
              lo=0.3, hi=1.5, group="brackets"),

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
    ParamSpec("fixing_layer_penetrated", "Layer penetrated by fixing (index)", "int", 0, "-",
              lo=0, hi=3, group="fixings"),

    # --- Rainscreen brackets --------------------------------------------------
    ParamSpec("bracket_chi_b", "Bracket point thermal bridge (chi)", "continuous", 0.028, "W/K",
              lo=0.001, hi=0.5, group="brackets"),

    # --- Steel material -------------------------------------------------------
    ParamSpec("steel_conductivity", "Steel conductivity", "continuous", 50.0, "W/mK",
              lo=10.0, hi=80.0, group="materials"),
    ParamSpec("steel_E", "Steel Young's modulus", "continuous", 205e9, "Pa",
              lo=190e9, hi=220e9, group="materials"),
    ParamSpec("steel_density", "Steel density", "continuous", 7850.0, "kg/m³",
              lo=7000.0, hi=8500.0, group="materials"),
    ParamSpec("steel_CO2", "Steel embodied carbon factor (A1-3)", "continuous", 2.91, "kgCO2e/kg",
              lo=0.1, hi=10.0, group="materials"),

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

    # --- Categorical scenario inputs (fixed-or-choice, never GA variables) ---
    ParamSpec("cladding_type", "Cladding type", "categorical",
              "Ceramic Open Jointed Rainscreen", "-",
              choices=CLADDING_TYPES, rangeable=False, group="cladding"),
    ParamSpec("backing_type", "Backing type", "categorical", "SFS", "-",
              choices=("SFS",), rangeable=False, group="sfs"),
    ParamSpec("sfs_location", "SFS location", "categorical", "oversail", "-",
              choices=("oversail", "infill"), rangeable=False, group="sfs"),
    ParamSpec("sfs_h_sfs", "SFS height (required if infill)", "continuous", None, "m",
              lo=0.5, hi=6.0, rangeable=False, optional=True, group="sfs"),
]

BY_KEY: dict[str, ParamSpec] = {p.key: p for p in PARAMETERS}

# The historic GA design variables, in x0..x7 order
GA_VARIABLE_KEYS = [p.key for p in PARAMETERS[:8]]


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
