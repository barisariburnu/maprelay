"""Public export layer names and their prepared PostGIS sources."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ExportLayer:
    table: str
    dimension: int
    min_zoom: int


LAYERS = {
    "landcover": ExportLayer("landcover", 3, 6),
    "water": ExportLayer("water", 3, 6),
    "waterways": ExportLayer("waterways", 2, 10),
    "buildings": ExportLayer("buildings", 3, 14),
    "roads": ExportLayer("roads", 2, 6),
    "railways": ExportLayer("railways", 2, 10),
    "places": ExportLayer("places", 1, 7),
    "poi": ExportLayer("poi", 1, 15),
}

# DBF column names remain below the Shapefile ten-character limit.
FIELDS = ("name", "kind", "category", "ref", "rank", "area")
WEB_MERCATOR_WKT = 'PROJCS["WGS 84 / Pseudo-Mercator",GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563]],PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]],PROJECTION["Mercator_1SP"],PARAMETER["central_meridian",0],PARAMETER["scale_factor",1],PARAMETER["false_easting",0],PARAMETER["false_northing",0],UNIT["metre",1],AXIS["Easting",EAST],AXIS["Northing",NORTH],EXTENSION["PROJ4","+proj=merc +a=6378137 +b=6378137 +lat_ts=0 +lon_0=0 +x_0=0 +y_0=0 +k=1 +units=m +nadgrids=@null +wktext +no_defs"],AUTHORITY["EPSG","3857"]]'
