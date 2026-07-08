"""Stick-system curtain-wall domain types.

Layered composition, matching how a curtain wall is built up:

    Material (E, allowable stress)
        └── Section: RHS (steel add-on) | AluminiumProfile (proprietary)
                └── Mullion / Transom (members, each holding a section)
                        └── StickSystemCurtainWall

Both section types expose the same interface (Ix, Zx, depth, mass_per_m, area,
material) so the structural functions in models.structural.mullion are
polymorphic over them. Only the mullion is load-checked for now; the transom is
modelled (class + section) ready for its own check and embodied carbon later.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Union

from models.geometry.general import Material


@dataclass
class AluminiumProfile:
    """A proprietary extruded aluminium mullion/transom profile (e.g. Schüco)."""
    ref: str
    depth: float          # m
    Ix: float             # m⁴ — major (wind) axis second moment of area
    Zx: float             # m³ — major-axis elastic section modulus
    mass_per_m: float     # kg/m
    area: float           # m²
    material: Material     # carries E (Pa), allowable_stress (Pa), CO2, density


@dataclass
class RHS:
    """A steel rectangular/hollow section used as an add-on (reinforcing) member."""
    ref: str
    depth: float          # m
    Ix: float             # m⁴
    Zx: float             # m³
    mass_per_m: float     # kg/m
    area: float           # m²
    material: Material     # carries E (Pa), allowable_stress (Pa), CO2, density


Section = Union[RHS, AluminiumProfile]

# Support conditions recognised by the member structural check.
SUPPORT_CONDITIONS = ("pinned_sliding", "fixed_sliding", "fixed_free", "fixed_fixed")


@dataclass
class Mullion:
    """A vertical member spanning floor-to-floor, loaded over its tributary bay
    width. Provides the (section, span, trib_width, support_condition) interface
    the member structural check reads."""
    section: Section
    span: float                       # m (= storey / wall height)
    bay_a: float                      # m — bay width to one side
    bay_b: float                      # m — bay width to the other side
    support_condition: str            # one of SUPPORT_CONDITIONS
    point_load: float = 0.0           # N — reserved (0 for now)
    trib_width: float = field(init=False)

    def __post_init__(self):
        self.trib_width = (self.bay_a + self.bay_b) / 2.0
        if self.support_condition not in SUPPORT_CONDITIONS:
            raise ValueError(
                f"Unknown support_condition '{self.support_condition}'. "
                f"Expected one of: {SUPPORT_CONDITIONS}"
            )


@dataclass
class Transom:
    """A horizontal member spanning between mullions. Same (section, span,
    trib_width, support_condition) interface as Mullion so the future transom
    check reuses the same primitives. Geometry is a placeholder for now — the
    transom is not yet load-checked or counted in embodied carbon."""
    section: Section
    span: float = 0.0                 # m (= bay width)
    trib_width: float = 0.0           # m (= panel height tributary)
    support_condition: str = "pinned_sliding"
    point_load: float = 0.0


@dataclass
class StickSystemCurtainWall:
    """A stick-system curtain wall: a mullion and a transom."""
    mullion: Mullion
    transom: Transom
