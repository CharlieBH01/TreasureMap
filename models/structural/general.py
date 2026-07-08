"""Shared structural primitives (SI units), reused by both the SFS and mullion
checks.

All functions use SI base units throughout:
    length        → m
    force         → N
    pressure      → Pa  (N/m²)
    linear load   → N/m
    stress        → Pa  (N/m²)
    second moment → m⁴
    mass          → kg
"""
import os

_STEEL_DENSITY = 7850.0  # kg/m³ — default density for structural steel
_ALU_DENSITY = 2700.0    # kg/m³ — default density for aluminium

# Repo-root data directory (…/TreasureMap/data), resolved from this file at
# …/TreasureMap/models/structural/general.py.
_DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data",
)


def calcDeflection_line_simple(load: float, I: float, E: float, length: float) -> float:
    """Mid-span deflection of a simply supported beam under uniformly
    distributed load. All SI: load N/m, I m⁴, E Pa, length m. Returns m."""
    return 5 * load * length ** 4 / (384 * E * I)


def calcI_req(load: float, maxdeflection: float, E: float, length: float) -> float:
    """Required major-axis second moment of area for a simply supported beam
    under UDL not to exceed a deflection limit. All SI. Returns m⁴."""
    return 5 * load * length ** 4 / (384 * E * maxdeflection)
