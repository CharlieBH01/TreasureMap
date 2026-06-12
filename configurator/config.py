"""Fixed/Range value types and the FacadeConfig container.

A FacadeConfig always holds a COMPLETE values dict (every registry key maps to
a Fixed or Range); keys missing from user input are filled from the registry
defaults. JSON wire format (what Django receives):

    { "values": { "sfs_spacing_hor": {"type": "fixed", "value": 0.3},
                  "section_row":     {"type": "range", "lo": 1, "hi": 25} },
      "ga": {"n_gen": 500, "seed": 42} }
"""
from dataclasses import dataclass, field
from typing import Optional, Union

from configurator.parameters import (
    PARAMETERS, GA_VARIABLE_KEYS, ConfigError, get_spec, validate_value,
)


@dataclass(frozen=True)
class Fixed:
    value: object


@dataclass(frozen=True)
class Range:
    lo: float
    hi: float
    step: Optional[float] = None
    set: Optional[tuple] = None   # explicit subset for discrete params


ParamValue = Union[Fixed, Range]


def _validate_range(spec, rng: Range) -> ParamValue:
    """Validate a Range against its spec; may normalise to Fixed."""
    if not spec.rangeable:
        raise ConfigError(
            f"'{spec.key}' cannot be set as a range — choose a fixed value"
            + (f" from {spec.choices}" if spec.choices else "")
        )
    if rng.set is not None:
        if len(rng.set) == 0:
            raise ConfigError(f"'{spec.key}' range set must not be empty")
        for v in rng.set:
            validate_value(spec, v)
        if len(set(rng.set)) == 1:
            return Fixed(rng.set[0])
        return rng
    if rng.lo > rng.hi:
        raise ConfigError(f"'{spec.key}' range has lo > hi ({rng.lo} > {rng.hi})")
    validate_value(spec, rng.lo)
    validate_value(spec, rng.hi)
    if rng.lo == rng.hi:
        # Collapsed range -> fixed value (avoids zero-width GA variables)
        return Fixed(validate_value(spec, rng.lo))
    return rng


def _parse_param_value(spec, payload) -> ParamValue:
    """Parse one JSON parameter entry into Fixed/Range. Bare scalars are
    treated as fixed values for convenience."""
    if not isinstance(payload, dict):
        return Fixed(validate_value(spec, payload))
    ptype = payload.get("type")
    if ptype == "fixed":
        if "value" not in payload:
            raise ConfigError(f"'{spec.key}': fixed entry requires 'value'")
        return Fixed(validate_value(spec, payload["value"]))
    if ptype == "range":
        if "set" in payload and payload["set"] is not None:
            return _validate_range(spec, Range(lo=0, hi=0, set=tuple(payload["set"])))
        if "lo" not in payload or "hi" not in payload:
            raise ConfigError(f"'{spec.key}': range entry requires 'lo' and 'hi'")
        return _validate_range(
            spec, Range(lo=payload["lo"], hi=payload["hi"], step=payload.get("step"))
        )
    raise ConfigError(f"'{spec.key}': entry 'type' must be 'fixed' or 'range', got {ptype!r}")


@dataclass
class FacadeConfig:
    values: dict[str, ParamValue]            # always complete
    ga: dict = field(default_factory=dict)   # n_gen / pop_size / seed overrides

    # ----- constructors ------------------------------------------------------
    @classmethod
    def from_defaults(cls) -> "FacadeConfig":
        """All parameters fixed at their registry defaults."""
        return cls(values={p.key: Fixed(p.default) for p in PARAMETERS})

    @classmethod
    def default_ga_config(cls) -> "FacadeConfig":
        """Reproduce the historic 8-variable optimisation: the original GA
        design variables ranged over their historic bounds, all else fixed."""
        cfg = cls.from_defaults()
        for key in GA_VARIABLE_KEYS:
            spec = get_spec(key)
            if spec.vtype == "discrete":
                cfg.values[key] = Range(lo=spec.lo, hi=spec.hi, set=spec.choices)
            else:
                cfg.values[key] = Range(lo=spec.lo, hi=spec.hi)
        return cfg

    @classmethod
    def from_json(cls, payload: dict) -> "FacadeConfig":
        """Build a config from the JSON wire format, overlaying user-supplied
        entries onto defaults. Raises ConfigError on any invalid entry."""
        if not isinstance(payload, dict):
            raise ConfigError("Config payload must be a JSON object")
        cfg = cls.from_defaults()
        user_values = payload.get("values", {})
        if not isinstance(user_values, dict):
            raise ConfigError("'values' must be an object of {param_key: entry}")
        for key, entry in user_values.items():
            spec = get_spec(key)
            cfg.values[key] = _parse_param_value(spec, entry)
        ga = payload.get("ga", {})
        if not isinstance(ga, dict):
            raise ConfigError("'ga' must be an object")
        for k, v in ga.items():
            if k not in ("n_gen", "pop_size", "seed", "log_every"):
                raise ConfigError(f"Unknown GA option '{k}'")
            if not isinstance(v, int) or v <= 0:
                raise ConfigError(f"GA option '{k}' must be a positive integer")
        cfg.ga = ga
        cls._cross_validate(cfg)
        return cfg

    @staticmethod
    def _cross_validate(cfg: "FacadeConfig") -> None:
        loc = cfg.values.get("sfs_location")
        h_sfs = cfg.values.get("sfs_h_sfs")
        if isinstance(loc, Fixed) and loc.value == "infill":
            if not isinstance(h_sfs, Fixed) or h_sfs.value is None:
                raise ConfigError("'sfs_h_sfs' is required when sfs_location is 'infill'")

    # ----- derived views -----------------------------------------------------
    def ranged_keys(self) -> list[str]:
        """Keys set as ranges, in registry order (stable GA variable order)."""
        return [p.key for p in PARAMETERS if isinstance(self.values[p.key], Range)]

    def is_all_fixed(self) -> bool:
        return not self.ranged_keys()

    def fixed_values(self) -> dict:
        """Resolved scalars for every Fixed parameter (ranged keys omitted)."""
        return {k: v.value for k, v in self.values.items() if isinstance(v, Fixed)}
