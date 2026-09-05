import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from geoserver.exporter import ExportRequest, write_shapefile
from geoserver.sld import build_sld


class ExportContract(unittest.TestCase):
    def test_bounds_reject_nonfinite_and_reversed_coordinates(self):
        for bounds in [(29, 40, 28, 41), (28, 41, 29, 40), (float("nan"), 40, 29, 41), (28, 40, 181, 41)]:
            with self.assertRaises(ValueError):
                ExportRequest("midnight", bounds, ["roads"])

    def test_unknown_layer_and_path_traversal_rejected(self):
        with self.assertRaises(ValueError):
            ExportRequest("../theme", (28, 40, 29, 41), ["roads"])
        with self.assertRaises(ValueError):
            ExportRequest("midnight", (28, 40, 29, 41), ["private_table"])

    def test_shapefile_portable_utf8_and_field_contract(self):
        import shapefile

        rows = [
            {
                "name": "İnönü Caddesi",
                "category": "primary",
                "geometry": {
                    "type": "MultiLineString",
                    "coordinates": [[[3230000, 4880000], [3230100, 4880100]]],
                },
            }
        ]
        with tempfile.TemporaryDirectory() as directory:
            result = write_shapefile(Path(directory), "roads", rows)
            with zipfile.ZipFile(result["path"]) as archive:
                self.assertEqual(
                    set(archive.namelist()), {"roads.shp", "roads.shx", "roads.dbf", "roads.prj", "roads.cpg"}
                )
                reader = shapefile.Reader(
                    shp=io.BytesIO(archive.read("roads.shp")),
                    shx=io.BytesIO(archive.read("roads.shx")),
                    dbf=io.BytesIO(archive.read("roads.dbf")),
                    encoding="utf-8",
                )
                self.assertEqual(reader.record(0).as_dict()["name"], "İnönü Caddesi")
                self.assertEqual(reader.numRecords, 1)
                self.assertTrue(all(len(f[0]) <= 10 for f in reader.fields[1:]))
                self.assertIn("3857", archive.read("roads.prj").decode())

    def test_sld_is_namespaced_and_references_export_fields(self):
        colors = json.loads(
            (Path(__file__).resolve().parents[1] / "styles/themes.json").read_text(encoding="utf-8")
        )["themes"]["midnight"]["colors"]
        root = ET.fromstring(build_sld("roads", colors))
        ns = {"sld": "http://www.opengis.net/sld", "ogc": "http://www.opengis.net/ogc"}
        self.assertEqual(root.tag, "{http://www.opengis.net/sld}StyledLayerDescriptor")
        self.assertGreater(len(root.findall(".//sld:Rule", ns)), 3)
        self.assertIn("category", [n.text for n in root.findall(".//ogc:PropertyName", ns)])


if __name__ == "__main__":
    unittest.main()
