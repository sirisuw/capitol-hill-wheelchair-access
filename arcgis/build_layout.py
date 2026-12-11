"""Export a two-panel ArcGIS Pro layout from the notebook's map."""
import argparse
from pathlib import Path

import arcpy


ROUTES = {
    "west": ("Seattle Central College", (35, 86, 138), "West exit"),
    "park": ("Cal Anderson Park", (82, 109, 41), "South exit"),
    "library": ("Capitol Hill Library", (121, 67, 112), "North exit"),
}
GRADES = [
    ("Below 5%", (27, 113, 111)),
    ("5% to below 8%", (181, 103, 21)),
    ("8% or higher", (156, 48, 61)),
    ("Unknown", (112, 117, 124)),
]
INK = (20, 44, 39)
MUTED = (67, 82, 75)


def rgb(color):
    return {"RGB": [*color, 100]}


def rectangle(x, y, width, height):
    points = [(x, y), (x, y + height), (x + width, y + height), (x + width, y)]
    return arcpy.Polygon(arcpy.Array([arcpy.Point(*point) for point in points]))


def classes(layer, field, styles, width, dashed=()):
    symbology = layer.symbology
    symbology.updateRenderer("UniqueValueRenderer")
    renderer = symbology.renderer
    renderer.fields = [field]
    renderer.useDefaultSymbol = False
    for group in renderer.groups:
        for item in group.items:
            label, color = styles[item.values[0][0]]
            item.label = label
            item.symbol.color = rgb(color)
            item.symbol.size = width
    layer.symbology = symbology
    definition = layer.getDefinition("V3")
    for group in definition.renderer.groups:
        for category in group.classes:
            if category.label in dashed:
                stroke = category.symbol.symbol.symbolLayers[0]
                effect = arcpy.cim.CreateCIMObjectFromClassName("CIMGeometricEffectDashes", "V3")
                effect.dashTemplate = [4, 3]
                stroke.effects = [effect]
    layer.setDefinition(definition)


def build(project_path, output_png, project_copy):
    project = arcpy.mp.ArcGISProject(str(project_path))
    route_map = project.listMaps("Map")[0]
    grade_map = project.copyItem(route_map, "Estimated street grade")
    routes = route_map.listLayers("Station routes")[0]
    grades = grade_map.listLayers("Estimated street grade (%)")[0]
    route_styles = {
        key: (name + (" (illustrative)" if key == "library" else ""), color)
        for key, (name, color, _) in ROUTES.items()
    }
    library_label = route_styles["library"][0]
    classes(routes, "route_key", route_styles, 2.8, (library_label,))
    classes(grades, "grade_class", {name: (name, color) for name, color in GRADES},
            1.65, ("Unknown",))

    for map_object, selected in ((route_map, routes), (grade_map, grades)):
        for layer in map_object.listLayers():
            if layer.isFeatureLayer:
                layer.visible = layer.name == selected.name
            if layer.name == "World Hillshade":
                layer.visible = False

    title = "Capitol Hill routes and grades"
    layout = project.createLayout(12, 8.7, "INCH", title)

    def text(x, y, value, size, color=INK, bold=False, halo=False):
        element = project.createTextElement(
            layout, arcpy.Point(x, y), "POINT", value, size, "Segoe UI",
            "Bold" if bold else "Regular",
        )
        definition = element.getDefinition("V3")
        symbol = definition.graphic.symbol.symbol
        symbol.symbol.symbolLayers[0].color = make_color(color)
        if halo:
            halo_symbol = arcpy.cim.CreateCIMObjectFromClassName("CIMPolygonSymbol", "V3")
            fill = arcpy.cim.CreateCIMObjectFromClassName("CIMSolidFill", "V3")
            fill.color = make_color((255, 255, 255))
            halo_symbol.symbolLayers = [fill]
            symbol.haloSymbol = halo_symbol
            symbol.haloSize = 1.3
        element.setDefinition(definition)
        return element

    def make_color(color):
        cim = arcpy.cim.CreateCIMObjectFromClassName("CIMRGBColor", "V3")
        cim.values = [*color, 100]
        return cim

    def line(x, y, width, color, dashed=False):
        geometry = arcpy.Polyline(arcpy.Array([arcpy.Point(x, y), arcpy.Point(x + width, y)]))
        element = project.createGraphicElement(layout, geometry)
        definition = element.getDefinition("V3")
        stroke = definition.graphic.symbol.symbol.symbolLayers[0]
        stroke.color = make_color(color)
        stroke.width = 2.5
        if dashed:
            effect = arcpy.cim.CreateCIMObjectFromClassName("CIMGeometricEffectDashes", "V3")
            effect.dashTemplate = [4, 3]
            stroke.effects = [effect]
        element.setDefinition(definition)

    text(.35, 8.03, "Capitol Hill Station", 31, bold=True)
    text(.36, 7.69, "Modeled routes and estimated street grade  |  Seattle, Washington", 13, MUTED)
    left, right, bottom, width, height = .35, 6.13, 2.15, 5.52, 5.12
    headings = [(left, "Routes from station exits"), (right, "Estimated street grade (%)")]
    for x, title_text in headings:
        heading = text(x, 7.36, title_text, 15, bold=True)
        heading.setAnchor("BOTTOM_MID_POINT")
        heading.elementPositionX = x + width / 2
        heading.elementPositionY = 7.36
    frames = [layout.createMapFrame(rectangle(x, bottom, width, height), map_object)
              for x, map_object in ((left, route_map), (right, grade_map))]
    extent = arcpy.Describe(routes).extent
    focus = arcpy.Extent(extent.XMin - 60, extent.YMin - 66, extent.XMax + 60, extent.YMax + 80)
    for frame in frames:
        frame.camera.setExtent(focus)

    extent = frames[0].camera.getExtent()
    def page_xy(point):
        return (left + width * (point.X - extent.XMin) / extent.width,
                bottom + height * (point.Y - extent.YMin) / extent.height)

    offsets = {
        "west": ((-.46, -.20), (-.73, -.19)),
        "park": ((.14, -.05), (.12, -.10)),
        "library": ((.15, -.10), (.10, .07)),
    }
    with arcpy.da.SearchCursor(routes, ["route_key", "SHAPE@"]) as cursor:
        for key, geometry in cursor:
            destination, color, station_exit = ROUTES[key]
            for point, label, offset in zip((geometry.firstPoint, geometry.lastPoint),
                                            (station_exit, destination), offsets[key]):
                x, y = page_xy(point)
                text(x - .052, y - .078, "●", 10, color, halo=True)
                text(x + offset[0], y + offset[1], label, 9, color, bold=True, halo=True)

    scale = 100 * width / extent.width
    for x in (left, right):
        line(x + .15, bottom + .17, scale, INK)
        text(x + .15, bottom + .21, "100 m", 8, bold=True, halo=True)
        text(x + width - .26, bottom + height - .38, "↑ N", 9, bold=True, halo=True)

    for i, (key, (label, color)) in enumerate(route_styles.items()):
        y = 1.83 - .26 * i
        line(left, y + .05, .35, color, key == "library")
        text(left + .46, y, label, 11)
    for i, (label, color) in enumerate(GRADES):
        x = right + 2.64 * (i % 2)
        y = 1.83 - .27 * (i // 2)
        line(x, y + .05, .34, color, label == "Unknown")
        text(x + .44, y, label, 11)
    text(right, 1.25, "SDOT street-block estimates. Unknown grade is dashed.", 10, MUTED)
    text(left, .78, "Routes and crossing conditions are unverified. Data snapshot: December 6, 2026.", 10, MUTED)
    text(left, .48, "Analysis: OpenStreetMap contributors and Seattle Department of Transportation.", 8.5, MUTED)
    text(left, .24, f'<dyn type="layout" name="{title}" property="serviceLayerCredits"/>', 6.5, MUTED)

    export = arcpy.mp.CreateExportFormat("PNG", str(output_png))
    export.resolution = 145
    layout.export(export)
    if project_copy:
        project.saveACopy(str(project_copy))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("image", type=Path)
    parser.add_argument("--project-copy", type=Path)
    args = parser.parse_args()
    if args.project_copy and args.project_copy.exists():
        parser.error("Choose a new project-copy path.")
    build(args.project.resolve(), args.image.resolve(),
          args.project_copy.resolve() if args.project_copy else None)
