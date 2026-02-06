
# test_functions.py
import math
import random
from typing import Dict, Tuple, List, Callable


Vector = Dict[str, float]

# ---------- Helper: bound definitions ----------
BOUNDS: Dict[str, List[Tuple[float, float]]] = {
    "f1": [(-2, 6), (-5, 3), (-2, 3)],                      # x, y, z
    "f2": [(-5.12, 5.12), (-5.12, 5.12), (-5.12, 5.12)],    # x1, x2, x3
    "f3": [(-1, 2), (-1, 2), (-1, 1), (-1, 1)],             # x, y, z, w
    "f4": [(0, 1), (0, 1), (0, 1)],                         # simplex, also x+y+z<=1
    "f1_noisy": [(-2, 6), (-5, 3), (-2, 3)],                # x, y, z
    "f6": [(-2, 2), (-1, 4), (-1, 4), (-2, 2)],             # x, y, z, w
}

# ---------- Functions ----------

def f1(x: float, y: float, z: float) -> float:
    # Concave quadratic with cross-term
    return 10.0 - ((x - 2.0)**2 + 2.0*(y + 1.0)**2 + 0.5*(z - 0.5)**2) - 0.8*(x - 2.0)*(y + 1.0)

def f2(x1: float, x2: float, x3: float) -> float:
    # Negative Rastrigin (max at 0,0,0 equals 0)
    A = 10.0
    s = (x1**2 - A*math.cos(2*math.pi*x1)) \
      + (x2**2 - A*math.cos(2*math.pi*x2)) \
      + (x3**2 - A*math.cos(2*math.pi*x3))
    return -(A*3 + s)

def f3(x: float, y: float, z: float, w: float) -> float:
    # Ridge along x + y = 1; z=0.2, w=-0.3
    return -((x + y - 1.0)**2 + 0.1*(z - 0.2)**2 + 0.1*(w + 0.3)**2)

def f4(x: float, y: float, z: float) -> float:
    # Constrained peak on simplex: x>=0, y>=0, z>=0, x+y+z<=1
    # Return -inf if infeasible so optimizers learn feasibility
    if (x < 0) or (y < 0) or (z < 0) or (x + y + z > 1.0):
        return float("-inf")
    return -((x - 0.6)**2 + (y - 0.2)**2 + (z - 0.2)**2)

def f1_noisy(x: float, y: float, z: float, sigma: float = 0.02) -> float:
    return f1(x, y, z) + random.gauss(0.0, sigma)

def f6(x: float, y: float, z: float, w: float) -> float:
    # Chained banana-like bowl, flipped to maximize
    return 5.0 - ((y - x**2)**2 + 0.5*(z - y**2)**2 + 0.1*(w - z)**2)

# ---------- Ground-truth info ----------

GLOBAL_MAX = {
    "f1":      {"x": 2.0, "y": -1.0, "z": 0.5,  "value": 10.0},
    "f2":      {"x1": 0.0, "x2": 0.0, "x3": 0.0, "value": 0.0},
    "f3":      {"note": "Any (x,y) with x+y=1, z=0.2, w=-0.3; value=0.0"},
    "f4":      {"x": 0.6, "y": 0.2, "z": 0.2,  "value": 0.0, "feasible": True},
    "f1_noisy":{"x": 2.0, "y": -1.0, "z": 0.5, "value≈": 10.0, "noise_sigma": 0.02},
    "f6":      {"x": 0.0, "y": 0.0, "z": 0.0,  "w": 0.0, "value": 5.0},
}

# Convenience registry
FUNC_REGISTRY: Dict[str, Callable] = {
    "f1": f1,
    "f2": f2,
    "f3": f3,
    "f4": f4,
    "f1_noisy": f1_noisy,
    "f6": f6,
}
