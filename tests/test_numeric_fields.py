from pathlib import Path

import pytest

from geoserver.exporter import write_shapefile


def test_large_numeric_values_fail_instead_of_truncating(tmp_path):
    row = {
        "area": 1e25,
        "geometry": {"type": "MultiPolygon", "coordinates": [[[[1, 1], [1, 2], [2, 2], [1, 1]]]]},
    }
    with pytest.raises(ValueError, match="numeric field range"):
        write_shapefile(Path(tmp_path), "buildings", [row])
