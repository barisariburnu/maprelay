"""Generate portable SLD 1.0 styles from the application's color palette.

This is an explicit WMS cartographic profile, not a lossless MapLibre translator.
"""

import re
import xml.etree.ElementTree as ET

from .catalog import LAYERS

SLD = "http://www.opengis.net/sld"
OGC = "http://www.opengis.net/ogc"
ET.register_namespace("", SLD)
ET.register_namespace("ogc", OGC)


def node(parent, tag, text=None, **attributes):
    result = ET.SubElement(parent, "{" + SLD + "}" + tag, attributes)
    if text is not None:
        result.text = str(text)
    return result


def css(parent, name, value):
    node(parent, "CssParameter", value, name=name)


def build_sld(layer_name: str, colors: dict) -> bytes:
    spec = LAYERS[layer_name]
    if not all(isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) for v in colors.values()):
        raise ValueError("Palette colors must be six-digit hexadecimal values.")

    def color(key, fallback="#777777"):
        return colors.get(key, fallback)

    root = ET.Element("{" + SLD + "}StyledLayerDescriptor", version="1.0.0")
    named = node(root, "NamedLayer")
    node(named, "Name", layer_name)
    user = node(named, "UserStyle")
    node(user, "Title", layer_name.replace("_", " ").title())
    feature = node(user, "FeatureTypeStyle")

    def rule(title, category=None, min_zoom=None):
        r = node(feature, "Rule")
        node(r, "Name", title)
        if category:
            f = ET.SubElement(r, "{" + OGC + "}Filter")
            eq = ET.SubElement(f, "{" + OGC + "}PropertyIsEqualTo")
            ET.SubElement(eq, "{" + OGC + "}PropertyName").text = "category"
            ET.SubElement(eq, "{" + OGC + "}Literal").text = category
        zoom = spec.min_zoom if min_zoom is None else min_zoom
        if zoom:
            node(r, "MaxScaleDenominator", 559082264.0287178 / (2**zoom))
        return r

    def polygon(r, fill_color, outline=None):
        symbol = node(r, "PolygonSymbolizer")
        css(node(symbol, "Fill"), "fill", fill_color)
        if outline:
            css(node(symbol, "Stroke"), "stroke", outline)

    def line(r, stroke, width, dash=None):
        symbol = node(r, "LineSymbolizer")
        paint = node(symbol, "Stroke")
        css(paint, "stroke", stroke)
        css(paint, "stroke-width", width)
        css(paint, "stroke-linejoin", "round")
        css(paint, "stroke-linecap", "round")
        if dash:
            css(paint, "stroke-dasharray", dash)

    def label(r, fill, size=11, along_line=False):
        symbol = node(r, "TextSymbolizer")
        value = node(symbol, "Label")
        ET.SubElement(value, "{" + OGC + "}PropertyName").text = "name"
        font = node(symbol, "Font")
        css(font, "font-family", "SansSerif")
        css(font, "font-size", size)
        if along_line:
            node(node(symbol, "LabelPlacement"), "LinePlacement")
        halo = node(symbol, "Halo")
        node(halo, "Radius", 1.2)
        css(node(halo, "Fill"), "fill", color("halo", "#ffffff"))
        css(node(symbol, "Fill"), "fill", fill)
        node(symbol, "VendorOption", "true", name="conflictResolution")
        if along_line:
            node(symbol, "VendorOption", "true", name="followLine")

    if layer_name == "roads":
        for category, width in [
            ("path", 0.6),
            ("service", 1),
            ("street", 1.3),
            ("secondary", 2),
            ("primary", 2.6),
            ("trunk", 3.1),
            ("motorway", 3.6),
        ]:
            r = rule(category, category, min_zoom=12 if category in ("path", "service", "street") else 5)
            line(r, color("roads_outline"), width + 1)
            line(r, color("roads_service" if category == "path" else "roads_" + category), width)
        label(rule("road_names", min_zoom=14), color("label_roads"), 10, True)
    elif layer_name == "landcover":
        for category in (
            "forest",
            "green",
            "agriculture",
            "industrial",
            "military",
            "residential",
            "bare",
            "wetland",
        ):
            polygon(rule(category, category), color("landcover_" + category))
    elif spec.dimension == 3:
        polygon(
            rule("fill"), color(layer_name), color("buildings_outline") if layer_name == "buildings" else None
        )
    elif spec.dimension == 2:
        key = "boundary" if layer_name == "world_boundary" else layer_name
        line(rule("line"), color(key), 1.2, "4 3" if layer_name in ("railways", "world_boundary") else None)
    else:
        r = rule("labels")
        symbol = node(r, "PointSymbolizer")
        graphic = node(symbol, "Graphic")
        mark = node(graphic, "Mark")
        node(mark, "WellKnownName", "circle")
        css(node(mark, "Fill"), "fill", color("label_city", "#dddddd"))
        node(graphic, "Size", 3)
        label(r, color("label_poi" if layer_name == "poi" else "label_city", "#dddddd"), 12)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
