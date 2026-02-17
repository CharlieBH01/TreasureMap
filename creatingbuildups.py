
import models.Geometries2 as Geo


layers = [
    Geo.Layer("Cladding panel", position=0, thickness=0.004, conductivity=200.0),
    Geo.Layer("Ventilated cavity", position=1, thickness=0.040, conductivity=0.18),
    Geo.Layer("Breather membrane", position=2, thickness=0.001, conductivity=0.20),
    Geo.Layer("External sheathing", position=3, thickness=0.0125, conductivity=0.23),
    Geo.Layer("Insulation between studs", position=4, thickness=0.100, conductivity=0.036),
    Geo.Layer("Internal sheathing", position=5, thickness=0.0125, conductivity=0.23),
]

# Generic buildup
buildup = Geo.SFSRainscreenBuildUp(
    name="buildup 1",
    layers=layers,
)
print("R_T:", buildup.R_T)
print("U_centre (generic):", buildup.U_centre)


