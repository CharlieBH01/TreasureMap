"""Façade domain model.

Split across submodules by façade system (general / sfs / mullion / glass) but
re-exported here so callers can keep using a single namespace, e.g.
`from models.geometry import SFS, BuildUp` or `import models.geometry as Geo`.
"""
from models.geometry.general import (
    Material, Layer, BuildUp, Slab, Fixing, FixingArrangement,
    Bracket, BracketArrangement, Facade,
)
from models.geometry.sfs import Profile_C, SFS
from models.geometry.mullion import (
    AluminiumProfile, RHS, Section,
    Mullion, Transom, StickSystemCurtainWall, SUPPORT_CONDITIONS,
)
from models.geometry.glass import GlassBuildUp

__all__ = [
    "Material", "Layer", "BuildUp", "Slab", "Fixing", "FixingArrangement",
    "Bracket", "BracketArrangement", "Facade",
    "Profile_C", "SFS",
    "AluminiumProfile", "RHS", "Section",
    "Mullion", "Transom", "StickSystemCurtainWall", "SUPPORT_CONDITIONS",
    "GlassBuildUp",
]
