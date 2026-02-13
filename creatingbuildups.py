
import models.Topology as Topology


layers = [
    Topology.Layer("Cladding panel", position=10, thickness=0.004, conductivity=200.0),
    Topology.Layer("Ventilated cavity", position=20, thickness=0.040, conductivity=0.18),
    Topology.Layer("Breather membrane", position=25, thickness=0.001, conductivity=0.20),
    Topology.Layer("External sheathing", position=30, thickness=0.0125, conductivity=0.23),
    Topology.Layer("Insulation between studs", position=40, thickness=0.100, conductivity=0.036),
    Topology.Layer("Internal sheathing", position=90, thickness=0.0125, conductivity=0.23),
]

# Generic buildup
buildup = Topology.SFS_Rainscreen_Buildup(
    name="RS-01",
    layers=layers,
    backing_type="SFS",
    cladding_type="Rainscreen"
)
print("R_T:", buildup.R_T)
print("U_centre (generic):", buildup.U_centre)

# SFS-specific variant (same layers passed in)
sfs_buildup = Topology.SFSRainscreenBuildUp(
    name="RS-01 SFS",
    layers=layers,
    backing_type="concrete",
    cladding_type="rainscreen",
    insulation_depth_studs=0.100,
    flange_width=0.05,
    stud_depth=0.15
)
print("U_centre (SFS):", sfs_buildup.U_centre)
