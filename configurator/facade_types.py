"""Facade types and parameter groups.

A FacadeType declares which parameter groups apply to it — the frontend only
shows groups the selected type includes. One type exists today (SFS rainscreen
uses every group); new types register here with their subset of groups and any
per-type default overrides.

Group gating is informational in v1 (the frontend filters; the backend still
accepts any registry parameter). Server-side enforcement can be added in
FacadeConfig.from_json later without changing this registry.
"""
from dataclasses import dataclass, field

from configurator.parameters import PARAMETERS, ConfigError


@dataclass(frozen=True)
class GroupSpec:
    key: str    # matches ParamSpec.group
    label: str


# Display order for the frontend form
GROUPS: list[GroupSpec] = [
    GroupSpec("general", "General information"),
    GroupSpec("geometry", "Geometry"),
    GroupSpec("buildup", "Wall build-up"),
    GroupSpec("sfs", "SFS system"),
    GroupSpec("mullions", "Mullion system"),
    GroupSpec("fixings", "Cladding fixings"),
    GroupSpec("brackets", "Rainscreen brackets"),
    GroupSpec("slab", "Slab thermal bridge"),
    GroupSpec("loading", "Loading"),
    GroupSpec("materials", "Materials"),
]

GROUPS_BY_KEY = {g.key: g for g in GROUPS}


@dataclass(frozen=True)
class FacadeType:
    key: str
    label: str
    description: str
    groups: tuple              # included group keys, display order
    overrides: dict = field(default_factory=dict)   # param_key -> default value


FACADE_TYPES: list[FacadeType] = [
    FacadeType(
        key="rainscreen",
        label="Rainscreen",
        description="Rainscreen cladding (ventilated cavity, bracket-supported). "
                    "The backing system is chosen via Backing type.",
        groups=tuple(g.key for g in GROUPS if g.key != "mullions"),
        overrides={"facade_type": "rainscreen"},
    ),
    FacadeType(
        key="stick",
        label="Stick-system curtain wall",
        description="Stick-system curtain wall — mullion structural check only "
                    "for now; glass and thermal performance come later.",
        groups=("general", "geometry", "mullions", "loading", "materials"),
        overrides={"facade_type": "stick"},
    ),
]

FACADE_TYPES_BY_KEY = {t.key: t for t in FACADE_TYPES}


def get_facade_type(key: str) -> FacadeType:
    try:
        return FACADE_TYPES_BY_KEY[key]
    except KeyError:
        raise ConfigError(
            f"Unknown facade type '{key}'. Known types: {sorted(FACADE_TYPES_BY_KEY)}"
        )


# Registry drift guards: fail at import, not at request time
_param_groups = {p.group for p in PARAMETERS}
_unknown_param_groups = _param_groups - set(GROUPS_BY_KEY)
assert not _unknown_param_groups, (
    f"ParamSpec.group values missing from GROUPS: {_unknown_param_groups}"
)
for _t in FACADE_TYPES:
    _unknown = set(_t.groups) - set(GROUPS_BY_KEY)
    assert not _unknown, f"FacadeType '{_t.key}' references unknown groups: {_unknown}"
    _unknown_overrides = set(_t.overrides) - {p.key for p in PARAMETERS}
    assert not _unknown_overrides, (
        f"FacadeType '{_t.key}' overrides unknown parameters: {_unknown_overrides}"
    )
