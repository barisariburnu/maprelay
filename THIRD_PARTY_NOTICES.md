# Provenance and third-party notices

MapRelay is a standalone project. Its server, osm2pgsql flex pipeline, database layout, style generator and default palettes were newly implemented for MapRelay. It does not include the original server, SQL, palettes, style templates, documentation, screenshots or repository history from `gkhnyknt/osm-vector-tiles`.

The independently written Shapefile/SLD exporter, GeoServer uploader, export interface and related tests created during development of this workflow are reused under MapRelay's MIT license. They were not part of the third-party repository. This is not a claim that the earlier third-party application was relicensed.

## Bundled browser assets

| Component | Version / origin | License | License file |
|---|---|---|---|
| MapLibre GL JS | 6.7.0, official `maplibre-gl` npm package | BSD-3-Clause | `web/vendor/LICENSE.txt` |
| Noto Sans Regular glyphs | MapLibre demo font endpoint, ranges 0–255, 256–511, 512–767 and 8192–8447 | SIL Open Font License 1.1 | `web/fonts/LICENSE.txt` |

The browser library and fonts retain their own licenses. MapRelay's MIT license does not replace them. Additional dependencies installed in Docker images retain their licenses, including FastAPI, Uvicorn, Psycopg, PyShp, PostgreSQL/PostGIS, osm2pgsql, osmium-tool, GDAL, Playwright and the operating-system packages. GeoServer is a separate optional validation service, not bundled application source.

Glyph download source: `https://demotiles.maplibre.org/font/Noto%20Sans%20Regular/{range}.pbf`. The downloaded ranges are served from this repository at runtime, so the demo service is not contacted by the browser. Noto's upstream project is https://github.com/notofonts/latin-greek-cyrillic.

## OpenStreetMap data

OSM data is licensed separately under the Open Database License (ODbL), with attribution to **© OpenStreetMap contributors**. Imported data and generated snapshots are not covered by MapRelay's MIT license. Export manifests and publishing instructions retain the attribution and link to https://www.openstreetmap.org/copyright. Display this attribution in consuming maps and follow applicable ODbL obligations when distributing databases or derived databases.

The local demonstration PBF is intentionally excluded from Git. Public source distributions contain neither institutional data nor database credentials.
