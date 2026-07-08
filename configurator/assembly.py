"""Builds the facade domain-object graph from a complete values dict.

This is the object-graph construction previously inlined in GA.evaluate(),
lifted verbatim with each literal replaced by its registry parameter. It is
shared by the single-design calculator and the GA evaluation worker, so both
paths produce identical physics for identical values.
"""
from models.geometry import (
    Layer, Material, SFS, BuildUp, Slab, Fixing, FixingArrangement,
    Bracket, BracketArrangement, Facade,
    Mullion, Transom, StickSystemCurtainWall,
)
import models.structural as Structural


def build_facade(values: dict) -> tuple:
    """Assemble the domain graph from a complete {param_key: scalar} dict.

    Dispatches on values["facade_type"]:
      - "rainscreen" → (facade, sfs, buildup); structural calc reads (sfs, buildup)
      - "stick"      → (facade, curtain_wall, None); structural calc reads curtain_wall

    The second slot is the system object the structural check needs; callers
    branch on facade_type to interpret it.
    """
    if values.get("facade_type", "rainscreen") == "stick":
        return _build_stick(values)
    return _build_rainscreen(values)


def _build_stick(values: dict) -> tuple[Facade, StickSystemCurtainWall, None]:
    """Stick-system curtain wall, built up layer by layer:
    material → section (RHS or aluminium profile) → mullion & transom → wall.

    The construction type is chosen once for the whole wall; the mullion and
    transom each select their own section of that type. Only the mullion is
    load-checked for now (see models.structural.mullion); the transom is built
    with a placeholder geometry, ready for its own check later.
    """
    if values["mullion_construction_type"] == "add_on":
        material = Structural.make_steel_material(co2=values["steel_CO2"])
        mull_sec = Structural.lookupRHS(int(values["mullion_rhs_section_row"]), material)
        trans_sec = Structural.lookupRHS(int(values["transom_rhs_section_row"]), material)
    else:
        material = Structural.make_aluminium_material(co2=values["alu_CO2"])
        mull_sec = Structural.lookupAluminiumProfile(int(values["mullion_alu_section_row"]), material)
        trans_sec = Structural.lookupAluminiumProfile(int(values["transom_alu_section_row"]), material)

    mullion = Mullion(
        section=mull_sec,
        span=values["wall_height"],
        bay_a=values["mullion_bay_a"],
        bay_b=values["mullion_bay_b"],
        support_condition=values["mullion_support_condition"],
    )
    bay_width = (values["mullion_bay_a"] + values["mullion_bay_b"]) / 2.0
    # Placeholder transom geometry (not load-checked yet): spans a bay, takes a
    # half-storey panel as its tributary height.
    transom = Transom(section=trans_sec, span=bay_width, trib_width=values["wall_height"] / 2.0)

    scw = StickSystemCurtainWall(mullion=mullion, transom=transom)
    facade = Facade()
    facade.curtain_wall = scw
    return facade, scw, None


def _build_rainscreen(values: dict) -> tuple[Facade, SFS, BuildUp]:
    steel = Material(
        name="Steel",
        conductivity=values["steel_conductivity"],
        # Standard structural steel — not user-configurable
        E=205e9,
        density=7850.0,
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
    # Oversailing walls are driven by stud spacing, infill walls by stud count;
    # SFS.__post_init__ derives the other from whichever is given.
    location = values["sfs_location"]
    sfs = SFS(
        location=location,
        h_wall=values["wall_height"],
        steel=steel,
        spacingHor=values["sfs_spacing_hor"],
        sectionHor=profile,
        sectionVert=profile,
        insulation=insulation,
        h_sfs=values.get("sfs_h_sfs"),
        n_studs_hor=int(values["n_studs_hor"]) if location == "infill" else None,
        studSpacingVert=values["stud_spacing_vert"] if location == "oversail" else None,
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
        # Always penetrates the external insulation layer — engineering
        # decision, not user-configurable.
        layer_penetrated=0,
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
