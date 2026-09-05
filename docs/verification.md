# Local verification — 2026-09-05

All supported execution paths were exercised using Docker Linux containers.

- Imported a real Bursa OSM PBF through MapRelay's new Flex pipeline into PostgreSQL 17.5 / PostGIS 3.5, using osm2pgsql 1.8.0.
- Application ran as UID/GID 10001, with read-only application files and persistent theme/cache/export volumes.
- 15 unit/API tests passed; Ruff checks passed. Two Starlette test-client dependency deprecation warnings remain.
- Containerized Chromium verified actual rendered map features, theme studio, asynchronous export/download (HTTP 200), and a 390 px mobile viewport. No page errors, failed HTTP responses or horizontal overflow were reported.
- Exported eight layers and 44,751 features to a 4,384,385-byte publication ZIP.
- Uploaded the package to a separate GeoServer 3.0.1 instance and verified GetCapabilities and a nonblank 1200×900 PNG.
- WMS 1.3.0 EPSG:4326 axis-order handling produced the same image as WMS 1.1.1.
- Stopped the source PostGIS container and repeated the WMS request successfully, then restarted the database.
- Built the publisher from the exported package's own Dockerfile/Compose file. Its standalone dry run validated data and style checksums and layer order without connecting to GeoServer.
- Verified `.env`, PBF data and generated ZIPs are excluded from Git. No Windows launchers, executable binaries, host virtual environments or node_modules directories are included in the project source.

Local reference artifacts are in the ignored `test-results/` directory. The checked-in GitHub Actions workflow has not been asserted to have run remotely. These results establish regional functionality, not country/planet-scale performance or compatibility with every institutional GeoServer configuration.
