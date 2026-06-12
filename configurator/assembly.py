"""Builds the facade domain-object graph from a complete values dict.

This is the object-graph construction previously inlined in GA.evaluate(),
lifted verbatim with each literal replaced by its registry parameter. It is
shared by the single-design calculator and the GA evaluation worker, so both
paths produce identical physics for identical values.
"""
from models.Geometries2 import (
    Layer, Material, SFS, BuildUp, Slab, Fixing, FixingArrangement,
    Bracket, BracketArrangement, Facade,
)
import models.structural as Structural


def build_facade(values: dict) -> tuple[Facade, SFS, BuildUp]:
    """Assemble the domain graph from a complete {param_key: scalar} dict.

    Returns (facade, sfs, buildup): thermal and embodied-carbon calcs read the
    facade; the structural calc reads (sfs, buildup).
    """
    steel = Material(
        name="Steel",
        conductivity=values["steel_conductivity"],
        E=values["steel_E"],
        density=values["steel_density"],
        CO2=values["steel_CO2"],
    )
    profile = Structural.lookupSectionRow(int(values["section_row"]), steel)

    buildup = BuildUp(
        claddingType=values["cladding_type"],
        backingType=values["backing_type"],
        R_si=values["r_si"],
        R_se=values["r_se"],
        layers=[
            Layer("insulation", position=0, thickness=values["bu_insul_thickness"],
                  material=Material(name="insulation", conductivity=values["bu_insul_cond"])),
            Layer("external sheathing", position=1, thickness=values["bu_sheath_thickness"],
                  material=Material(name="sheathing", conductivity=values["bu_sheath_cond"])),
            Layer("internal air cavity", position=2, thickness=values["bu_aircav_thickness"],
                  material=Material(name="air cavity", resistance=values["bu_aircav_resistance"])),
            Layer("plasterboard", position=3, thickness=values["bu_plaster_thickness"],
                  material=Material(name="plasterboard", conductivity=values["bu_plaster_cond"])),
        ],
    )

    mineralWool = Material(name="Mineral Wool", conductivity=values["sfs_insulation_conductivity"])
    insulation = Layer(name="SFS Insulation", position=0,
                       thickness=values["sfs_insulation_depth"], material=mineralWool)
    sfs = SFS(
        location=values["sfs_location"],
        n_studs_hor=int(values["n_studs_hor"]),
        h_wall=values["wall_height"],
        steel=steel,
        spacingHor=values["sfs_spacing_hor"],
        sectionHor=profile,
        sectionVert=profile,
        insulation=insulation,
        h_sfs=values.get("sfs_h_sfs"),
    )
    buildup.sfs = sfs

    slab = Slab(
        L_slab=values["slab_L"],
        ThermalBridge=values["slab_thermal_bridge"],
        h_wall=values["wall_height"],
    )

    fixing = Fixing(
        conductivity=values["fixing_conductivity"],
        diameter=values["fixing_diameter"],
    )
    fixingArrangement = FixingArrangement(
        fixing=fixing,
        spacing_Hor=values["fixing_spacing_hor"],
        spacing_Vert=values["fixing_spacing_vert"],
        layer_penetrated=int(values["fixing_layer_penetrated"]),
        buildup=buildup,
    )

    rainscreenBracket = Bracket()
    rainscreenBracket.Chi_b = values["bracket_chi_b"]
    bracketArrangement = BracketArrangement(
        bracket=rainscreenBracket,
        spacing_bracket_vert=values["bracket_spacing_vert"],
        spacing_bracket_hor=values["bracket_spacing_hor"],
    )

    facade = Facade(
        buildup=buildup,
        slab=slab,
        fixingArrangement=fixingArrangement,
        bracketArrangement=bracketArrangement,
    )
    return facade, sfs, buildup
