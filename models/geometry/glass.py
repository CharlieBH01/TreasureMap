"""Glass build-up domain type.

Modelled in the same format as the opaque BuildUp (a stack of Layers with
surface resistances and calculated thermal fields), reusing the general Layer
class: a glass pane is a Layer with a conductive Material, a cavity is a Layer
with a resistance. No glass calc is wired in yet — this is the data shape that
the future glass stress/deflection and thermal checks will read.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from models.geometry.general import Layer


@dataclass
class GlassBuildUp:
    layers: list[Layer]            # panes and cavities, exterior → interior
    R_centre: float = field(init=False)
    R_T: float = field(init=False)
    U_centre: float = field(init=False)
    R_si: float = 0.13
    R_se: float = 0.13
    EC: Optional[float] = None  # Embodied Carbon (kg CO2e); calculated in sustainability module
