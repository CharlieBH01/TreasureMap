import models.Geometries2 as Geo
import models.structural as Structural

# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------

windLoad = 1500.0  # Pa (N/m²)

# GA will select a section reference as a discrete design variable.
# lookupSection() reads the Kingspan catalogue and populates Profile_C with
# depth, gauge, flangeWidth, I_y (m^4), and mass_per_m computed from area x density.
steel = Geo.Material(name="Steel", conductivity=50.0, E=205e9, density=7850.0)

profile = Structural.lookupSectionRow(2, steel)

insulation = Geo.Layer(
    name="SFS Insulation",
    position=0,
    thickness=0.150,
    material=Geo.Material(name="Mineral Wool", conductivity=0.035),
)

sfs = Geo.SFS(
    h_wall=4.0,
    n_studs_hor=3,
    steel=steel,
    spacingHor=0.45,        # overall stud spacing inc. intermediates (m) — thermal + mass
    spacingLoaded=0.45,     # loaded stud spacing (m) — structural calcs
    sectionHor=profile,
    sectionVert=profile,
    insulation=insulation,
)

layers = [
    Geo.Layer("insulation",         position=0, thickness=0.100, material=Geo.Material(name="Insulation",   conductivity=0.035)),
    Geo.Layer("external sheathing", position=1, thickness=0.0125,material=Geo.Material(name="Sheathing",    conductivity=0.187)),
    Geo.Layer("internal air cavity",position=2, thickness=0.050, material=Geo.Material(name="Air Cavity",   resistance=0.13)),
    Geo.Layer("plasterboard",       position=3, thickness=0.015, material=Geo.Material(name="Plasterboard", conductivity=0.25)),
]

buildup = Geo.BuildUp(
    layers=layers,
    claddingType="Ceramic Open Jointed Rainscreen",
    backingType="SFS",
    sfs=sfs,
)

# ---------------------------------------------------------------------------
# Forward structural analysis
# ---------------------------------------------------------------------------

results = Structural.calcStructuralPerformance_SFS(sfs, buildup, windLoad)
Utilation = Structural.calcUtilisation_SFS(sfs, buildup, windLoad)

# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------

_M4_TO_CM4 = 1e8

pass_fail = "PASS" if results["utilisation"] <= 1.0 else "FAIL"

print(f"Section          : {profile.__class__.__name__}  "
      f"depth={profile.depth*1000:.0f}mm  gauge={profile.gauge*1000:.1f}mm  flange={profile.flangeWidth*1000:.0f}mm")
print(f"I provided       : {results['I_provided_m4'] * _M4_TO_CM4:.2f} cm^4")
print(f"mass per m       : {profile.mass_per_m:.3f} kg/m  (from area x density)")
print(f"Deflection limit : {results['deflection_limit_m'] * 1000:.2f} mm  "
      f"(span/{Structural.calcDeflectionDivisor_SFS(buildup.claddingType)})")
print(f"Deflection       : {results['deflection_m'] * 1000:.2f} mm")
print(f"Utilisation      : {results['utilisation']:.3f}  ({pass_fail})")
print(f"I required       : {results['I_req_m4'] * _M4_TO_CM4:.2f} cm^4")
print(f"Mass per m2      : {results['mass_per_m2_kg']:.2f} kg/m2")
