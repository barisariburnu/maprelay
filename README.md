# MapRelay

**English** · [Türkçe](README.tr.md)

MapRelay is an MIT-licensed, Docker-only workspace for turning regional OpenStreetMap data into portable publications for an **existing GeoServer**. Import a PBF, preview a map, customize a palette, choose a region, and download Shapefiles plus SLD styles. Publish the package on your institutional GeoServer without giving that server access to the source database.

MapRelay is a standalone implementation with its own server, osm2pgsql Flex schema, style generator and palettes. It does not ship code, SQL or themes from the unlicensed application that originally inspired the workflow. See [provenance](THIRD_PARTY_NOTICES.md).

## Contents

- [Capabilities](#capabilities)
- [Architecture](#architecture)
- [Requirements](#requirements)
- [Quick start](#quick-start)
- [Publish to GeoServer](#publish-to-geoserver)
- [Configuration](#configuration)
- [Persistent data](#persistent-data)
- [Updates and backups](#updates-and-backups)
- [Development and tests](#development-and-tests)
- [API](#api)
- [Limitations and troubleshooting](#limitations-and-troubleshooting)
- [License and contribution](#license-and-contribution)

## Capabilities

- Regional OSM PBF import with a project-owned osm2pgsql Flex pipeline.
- Indexed EPSG:3857 PostGIS data and on-demand vector tiles.
- MapLibre map preview, Midnight and Paper palettes, and a persistent theme editor.
- Region and layer selection with an asynchronous export/download workflow.
- UTF-8 Shapefile ZIPs, SLD 1.0 styles, palette, manifest, checksums and publication instructions in each package.
- Docker-based publication to a new workspace on an existing GeoServer.
- Independent WMS serving from files uploaded to the destination; no source database credentials in the package.
- Docker-based unit/API, browser and optional live WMS verification.

## Architecture

```text
Geofabrik / OSM PBF
        │
        ▼
 tools container → osm2pgsql Flex → dedicated PostGIS
                                      │
                             app container
                             ├── vector map preview
                             ├── persistent theme studio
                             └── regional publication ZIP
                                           │ transfer files
                                           ▼
                                  publisher container
                                           │ GeoServer REST
                                           ▼
                              existing institutional GeoServer
                              Shapefile stores + SLD + layer group
                                           │
                                           ▼
                                      WMS clients
```

The optional local GeoServer is only a verification fixture. The default stack consists of the app and its source PostGIS database. No GeoServer is required to create an export.

## Requirements

- Docker Engine or Docker Desktop running Linux containers.
- Docker Compose v2 (`docker compose`), with support for profiles, build targets and service health dependencies.
- Internet access for initial image builds and downloading source data. Once images, regional data and bundled glyphs are present, the core map/export workflow runs locally.
- For a first city-sized trial, allocate about 4 GB RAM and 10 GB free disk to Docker. These are starting estimates, not guarantees. Larger PBFs need substantially more resources; split them before import.
- A browser for the operator UI. Publication requires network access and upload permissions on the destination GeoServer.

**No host Python, Node.js, PostgreSQL, osm2pgsql or GDAL installation is required.** All supported execution and verification commands below use Docker.

## Quick start

### 1. Configure

Download or clone this repository and open a terminal in its root. Copy `.env.example` to `.env` using your editor or file manager. Set a long random `DB_PASSWORD`; configure `DATA_BOUNDS` for the intended region.

To generate a password using Docker:

```sh
docker run --rm python:3.12-slim-bookworm python -c "import secrets; print(secrets.token_urlsafe(32))"
```

The default browser address is `http://127.0.0.1:8099`. If you change `APP_PORT`, update `PUBLIC_URL` to the same browser-visible address. Keep `.env` out of version control.

### 2. Start the database and build the importer

```sh
docker compose up -d database
docker compose build tools
```

The database is on the private Compose network. It has no published host port. Do not set `DB_HOST` to localhost: the Compose services use the internal `database` hostname.

### 3. Obtain a regional PBF

Place an existing city/region PBF in `data/`, or download one through the tools service. Example using Geofabrik Turkey data:

```sh
docker compose run --rm tools python pipeline/download.py https://download.geofabrik.de/europe/turkey-latest.osm.pbf /data/turkey.osm.pbf
```

The download command refuses an existing output filename and prints the SHA-256 digest. If you have a trusted expected digest, add `--sha256 DIGEST`. Computing a digest without comparing it to a trusted value is not source verification.

For the Bursa example, extract a small rectangle before import:

```sh
docker compose run --rm tools osmium extract -b 28.95,40.10,29.20,40.30 /data/turkey.osm.pbf -o /data/bursa.osm.pbf
```

Coordinates always mean **west, south, east, north** in WGS84. The importer can process complete ways extending beyond the extraction rectangle. Export clips them again to the selected bounds.

### 4. Import and start the application

```sh
docker compose run --rm tools python pipeline/import_osm.py /data/bursa.osm.pbf
docker compose up --build -d app
```

Open [MapRelay](http://127.0.0.1:8099/). The region above matches the default `.env.example` bounds. For another region, change `DATA_BOUNDS` before starting the app.

The import creates eight tables in the `maprelay` schema: `landcover`, `water`, `waterways`, `buildings`, `roads`, `railways`, `places` and `poi`. Geometry is projected to EPSG:3857 during import. No external coastline or Natural Earth tables, legacy views, or second SQL setup step are required.

If you start the app before importing, it can show zero available layers. Import data and reload the page.

### 5. Create a publication package

1. Select a palette, or open **Theme studio** to customize and save one.
2. Enter export bounds or click **Use current map view**.
3. Select the required layers and click **Create GeoServer package**.
4. Wait for completion and download the ZIP.

The package includes per-layer data ZIPs, SLD styles, `palette.json`, `manifest.json`, software license, publication guide, uploader, Dockerfile and a small standalone Compose file. No institution credentials or live source connection settings are included.

For a command-line export using the same persistent palettes:

```sh
docker compose run --rm tools python tools/export_geoserver.py --theme midnight --bbox 28.95 40.10 29.20 40.30
```

The command prints `/exports/EXPORT_ID.zip`. Copy it out without installing any tools on the host:

```sh
docker compose cp app:/exports/EXPORT_ID.zip ./publication.zip
```

## Publish to GeoServer

### From the extracted package

Transfer and extract the publication ZIP on a machine with Docker and access to the institution's GeoServer. Open a terminal in the extracted directory:

```sh
docker compose build publish
docker compose run --rm publish --url https://maps.example.org/geoserver --workspace bursa_20260905 --username publisher --dry-run
docker compose run --rm publish --url https://maps.example.org/geoserver --workspace bursa_20260905 --username publisher
```

The first run validates files, checksums and layer order without making network requests. The second prompts for the password without echo. The initial image build requires internet or a preloaded equivalent image. The destination GeoServer needs standard Shapefile and SLD support; no PostGIS connection or additional data plugin is used by this workflow.

The uploader creates a **new workspace**, uploads each data ZIP, assigns styles and creates an ordered layer group. It prints WMS GetCapabilities and GetMap URLs. Add the capabilities URL to QGIS or your institutional viewer and select the group. Retain the OpenStreetMap attribution in that viewer.

Existing workspaces are rejected. For an update, use a new dated workspace, validate it, then switch clients. A failed upload may leave a partial new workspace; inspect it before administrator-managed cleanup. The uploader never deletes previous publications.

Use HTTPS remotely. With a private certificate authority, build the publisher image with that CA trusted; do not disable TLS verification. If REST upload is not permitted, follow the manual Shapefile/SLD instructions in the package's `PUBLISHING.md`.

### From the source repository

Set `BUNDLE_DIRECTORY` in `.env` to an extracted package directory, then use the optional profile:

```sh
docker compose build publish
docker compose run --rm publish --url https://maps.example.org/geoserver --workspace bursa_20260905 --username publisher --dry-run
```

The publisher service is independent of the app and source database. It mounts only the selected bundle and does not inherit their passwords.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `DB_PASSWORD` | Required | Dedicated source PostGIS password |
| `BIND_ADDRESS` | `127.0.0.1` | Host address on which the operator app is published |
| `APP_PORT` | `8099` | Host app port |
| `PUBLIC_URL` | `http://127.0.0.1:8099` | Browser-visible base URL for tiles and fonts |
| `DATA_BOUNDS` | `[28.95,40.10,29.20,40.30]` | Initial preview/export rectangle, WGS84 |
| `OSM_SCHEMA` | `maprelay` | Dedicated source schema; lowercase SQL identifier |
| `ADMIN_ENABLED` | `1` | Enable palette modifications |
| `EXPORT_ENABLED` | `1` | Enable export API and downloads |
| `EXPORT_MAX_FEATURES` | `500000` | Total feature limit per package |
| `QUERY_TIMEOUT_MS` | `20000` | MVT query timeout; export statements have a separate 300 s timeout |
| `GEOSERVER_PORT` | `8089` | Optional test GeoServer host port |
| `GEOSERVER_PASSWORD` | Example must be changed | Optional test GeoServer password, not the institutional account |
| `BUNDLE_DIRECTORY` | `./bundle` | Extracted package mounted by the repository publisher service |

Run `docker compose config --quiet` to validate configuration without printing secrets. Do not publish the full output of `docker compose config` or container environment inspection.

## Persistent data

| Volume / directory | Content |
|---|---|
| `database_data` | Imported OSM and source database |
| `theme_data` | `themes.json` and operator palette edits |
| `tile_cache` | Cached MVT files |
| `export_data` | Completed publication ZIPs |
| `geoserver_data` | Optional test server stores/styles/configuration |
| `./data` | Host-mounted PBF input and tool outputs; excluded from Git |
| `./test-results` | Optional verification artifacts; excluded from Git |

Normal app restarts and image rebuilds preserve volumes. Initial defaults are copied to the theme volume only if it is empty. Source files are immutable inside the runtime container; UI theme editing changes persistent state, not Git files.

Export jobs run one at a time in one app process. Job status is held in memory and expires on restart or after 20 newer jobs. ZIPs remain in the export volume; copy them with `docker compose cp`. Manage old ZIPs and cache files according to your retention needs; TTL invalidates cache reads but does not impose a disk quota. Do not scale the app to multiple workers without replacing the in-memory job registry.

## Updates and backups

Before replacing input data, stop the app, back up the dedicated database and then import:

```sh
docker compose stop app
docker compose exec database pg_dump -U maprelay -d maprelay -Fc -f /tmp/maprelay.dump
docker compose cp database:/tmp/maprelay.dump ./maprelay.dump
docker compose run --rm tools python pipeline/import_osm.py /data/new-region.osm.pbf --replace
docker compose up -d app
```

`--replace` authorizes recreation of the MapRelay source tables. Imports are not an atomic blue/green data swap; a failed replacement needs recovery or a retry while the app remains stopped. Source replacement invalidates local cached tiles. Clients and external proxies may retain tiles until their cache expires. Existing exported packages and destination WMS publications do not update automatically.

Back up the themes with `docker compose cp app:/state/themes.json ./themes-backup.json`; copy required ZIPs similarly. A basic database restore into the stopped-app stack is:

```sh
docker compose cp ./maprelay.dump database:/tmp/maprelay.dump
docker compose exec database pg_restore -U maprelay -d maprelay --clean --if-exists /tmp/maprelay.dump
```

Restore only into the intended dedicated database after verifying the backup. Test recovery in a separate Compose project before relying on a backup strategy. `docker compose down` removes containers and the network but preserves named volumes. Adding `--volumes` also deletes the project's stored data; do not use it for a routine restart.

To rebuild after a source-code change:

```sh
docker compose up --build -d app
```

## Development and tests

```sh
docker compose build test
docker compose run --rm test
docker compose run --rm test ruff check server geoserver pipeline tools tests
```

The test image needs no database for unit/API tests. Tests cover export bounds, UTF-8 fields, numeric limits, checksums, refusing existing destination workspaces, theme persistence, invalid palettes and protected routes.

Browser verification requires imported data and a healthy app:

```sh
docker compose run --rm --build browser-test
```

It uses Chromium inside a Playwright container, checks actual rendered map features, export/download, the palette editor and mobile overflow. The test container shares the app's network namespace; this default test is intended for `PUBLIC_URL=http://127.0.0.1:8099`. A custom public hostname requires matching resolution or adapting the test environment.

Optional independent WMS verification:

```sh
docker compose --profile wms-test up -d geoserver
docker compose logs geoserver
docker compose run --rm test python tools/verify_publication.py --url http://geoserver:8080/geoserver
docker compose run --rm test python tools/verify-wms-axis.py
```

Wait for GeoServer to finish starting before running the test. The test publishes to a fresh `qa_*` workspace and produces capabilities, image and package checks. These test workspaces persist; remove obsolete ones through the test server's administration interface. Unit and lint checks are also configured in `.github/workflows/ci.yml` for GitHub Actions. A configured workflow is not evidence that a hosted CI run has occurred.

## API

| Endpoint | Purpose |
|---|---|
| `GET /health` | Source database reachability |
| `GET /themes` | Available palettes |
| `GET /styles/{key}.json` | Generated MapLibre style |
| `GET /tile/{z}/{x}/{y}.pbf` | Indexed MVT response, zoom 0–16 |
| `GET /admin/data` | Palette editor state |
| `PUT /admin/theme/{key}` | Save a validated palette |
| `POST /admin/default/{key}` | Change the default palette |
| `DELETE /admin/theme/{key}` | Delete a non-default palette |
| `GET /exports/options` | Available source layers and bounds |
| `POST /exports` | Start an export with `theme`, `bbox`, `layers` |
| `GET /exports/{id}` | Job progress and manifest |
| `GET /exports/{id}/download` | Download a completed package |

Interactive OpenAPI documentation is available at `/docs`.

## Limitations and troubleshooting

- **Regional product:** the default limit is 500,000 features; each Shapefile component stops before 1.8 GB. Split larger areas. No planet-scale performance claims, routing, search service or automatic OSM replication are provided.
- **Core OSM content:** eight thematic layers are classified by `pipeline/osm.lua`. Coastline-derived ocean/land masks and global country context are not included. This is not a full cartographic replacement for a worldwide commercial basemap.
- **Cartography:** SLD and MapLibre use the same palette but different rendering rules. Font metrics, labels, road casing and scale thresholds differ. Check the target WMS visually before switching institutional clients.
- **Encoding:** UTF-8 names are retained; values over 254 encoded bytes or out-of-range numeric fields fail rather than being truncated. DBF trailing spaces/null padding are normalized.
- **Fonts:** local Noto glyphs cover Latin/Turkish and punctuation. Additional writing systems require more glyph ranges. Destination WMS uses a GeoServer-local SansSerif font, independently of the preview fonts.
- **Empty map:** verify the import, `DATA_BOUNDS`, layer availability and `PUBLIC_URL`. Zoom-dependent layers such as buildings/POIs appear only at larger scales.
- **Unhealthy app:** inspect `docker compose logs app database`. Check that `.env` was configured before the database volume was initialized. Changing `DB_PASSWORD` later does not change the password stored in an existing PostgreSQL volume; perform a proper password rotation.
- **Export failed:** use a smaller region, check the reported limit or inspect app logs for geometry/query issues. Exports use a consistent read-only snapshot; source import should be performed with the app stopped.
- **WMS looks blank:** inspect the group/layer names, selected scale and `BGCOLOR`; WMS 1.1.1 EPSG:4326 uses longitude/latitude bounds, while 1.3.0 EPSG:4326 uses latitude/longitude.
- **Security:** there is no built-in login. Keep the operator UI on localhost or place it behind an authenticated TLS proxy with role restrictions. PostGIS is private by default. See [SECURITY.md](SECURITY.md).

## License and contribution

MapRelay application code is MIT licensed: [LICENSE](LICENSE). OSM data remains ODbL licensed and must display attribution. MapLibre and Noto fonts retain their own licenses: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Data and export credentials are never part of the public source repository.

Contributions are welcome under [CONTRIBUTING.md](CONTRIBUTING.md). This repository is prepared for publication; no hosting provider or institutional server is automatically created or modified by checking out the code.

Primary references: [osm2pgsql Flex manual](https://osm2pgsql.org/doc/manual-v1.html), [GeoServer REST stores](https://docs.geoserver.org/stable/en/user/rest/stores/), [OpenStreetMap copyright](https://www.openstreetmap.org/copyright).
