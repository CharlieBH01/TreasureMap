import models.Geometries2 as Geo
import models.ThermalCalcs as Thermal
import time

def U_total(layer0thickness = float,
            layer1thickness = float,
            layer2thickness = float,
            layer3thickness = float,
            studDepth = float,
            studGauge = float,
            flangeWidth = float,
            insulationDepth = float,
            h_wall = float,
            n_studs_hor = int,
            studSpacingHor=float,
            claddingType = str,
            backingType = str,
            L_slab=float,
            ThermalBridge=float,
            fixingConductivity=float,
            fixingDiameter=float,
            fixingSpacing_Hor = float,
            fixingSpacing_Vert = float,
            rainscreenBracketChi_b = float,
            rainscreen_bracket_spacing_vert=float,
            rainscreen_bracket_spacing_hor=float)-> float:
    
    layers = [
        Geo.Layer("insulation", position=0, thickness=layer0thickness, material=Geo.Material(name="insulation", conductivity=0.035)),
        Geo.Layer("external sheathing", position=1, thickness=layer1thickness, material=Geo.Material(name="sheathing", conductivity=0.187)),
        Geo.Layer("internal air cavity", position=2, thickness=layer2thickness, material=Geo.Material(name="air cavity", resistance=0.13)),
        Geo.Layer("plasterboard", position=3, thickness=layer3thickness, material=Geo.Material(name="plasterboard", conductivity=0.25))
    ]

    profile = Geo.Profile_C(studDepth=studDepth, studGauge=studGauge, flangeWidth=flangeWidth)

    sfs = Geo.SFS(
        insulationDepth=insulationDepth,
        h_wall = h_wall,
        n_studs_hor = n_studs_hor,
        studSpacingHor=studSpacingHor,
        sectionHor=profile,
        sectionVert=profile
    )

    buildup = Geo.BuildUp(layers=layers, claddingType=claddingType, backingType=backingType, sfs=sfs)
    buildup.R_T = Thermal.calcR_T(buildup)
    buildup.R_centre = Thermal.calcR_centre(buildup)
    buildup.U_centre = Thermal.calcRtoU(buildup.R_centre)

    slab = Geo.Slab(
        L_slab=L_slab,
        ThermalBridge=ThermalBridge,
        h_wall=h_wall,
    )

    slab.deltaU = Thermal.calcdeltaU_slab(slab)

    fixing = Geo.Fixing(
        conductivity=fixingConductivity,
        diameter=fixingDiameter
    )

    fixingArrangement = Geo.FixingArrangement(
        fixing=fixing,
        spacing_Hor = fixingSpacing_Hor,
        spacing_Vert = fixingSpacing_Vert,
        layer_penetrated=0, # assuming the fixing penetrates the insulation layer
        buildup=buildup
    )

    fixingArrangement.deltaU = Thermal.calcdeltaU_f(fixingArrangement=fixingArrangement)

    rainscreenBracket = Geo.Bracket()
    rainscreenBracket.Chi_b = rainscreenBracketChi_b # typical value for a bracket thermal bridge

    rainscreenBracketArrangement = Geo.BracketArrangement(bracket=rainscreenBracket, spacing_bracket_vert=rainscreen_bracket_spacing_vert, spacing_bracket_hor=rainscreen_bracket_spacing_hor)
    rainscreenBracketArrangement.deltaU = Thermal.calcdeltaU_b(rainscreenBracketArrangement)

    facade = Geo.Facade(
        buildup=buildup,
        slab=slab,
        fixingArrangement=fixingArrangement,
        bracketArrangement=rainscreenBracketArrangement,
    )

    facade.U_centre = Thermal.calcU_centre(facade)
    facade.U_total = Thermal.calcU_total(facade)
    #print(f"R_centre: {buildup.R_centre:.4f} m²K/W")
    #print(f"U_centre: {buildup.U_centre:.3f} W/m²K")
    #print(f"Delta U from slab: {slab.deltaU:.4f} W/m²K")
    #print(f"Delta U from fixings: {fixingArrangement.deltaU:.4f} W/m²K")
    #print(f"Delta U from bracket: {rainscreenBracketArrangement.deltaU:.4f} W/m²K")
    #print(f"Centre U-value of the facade: {facade.U_centre:.4f} W/m²K")
    #print(f"Total U-value of the facade: {facade.U_total:.4f} W/m²K")

    return facade.U_total


