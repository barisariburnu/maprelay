# Publish a MapRelay package on an existing GeoServer

This package contains a regional OSM snapshot. The destination GeoServer uses uploaded Shapefiles and SLD styles; it does not connect to MapRelay or its source PostGIS database.

## Docker publication

Extract the outer ZIP. Open a terminal in the extracted directory on a Docker-enabled computer that can reach the institutional GeoServer.

```sh
docker compose build publish
docker compose run --rm publish --url https://maps.example.org/geoserver --workspace bursa_20260905 --username publisher --dry-run
docker compose run --rm publish --url https://maps.example.org/geoserver --workspace bursa_20260905 --username publisher
```

The dry run validates paths, hashes and layer order without connecting to GeoServer. The actual run prompts for the password without echo. No host Python installation is needed. The initial Docker build needs internet access or a preloaded compatible base image. For offline transfer, build and save the publisher image on a connected machine, transfer/load it, and use that image at the destination.

The tool creates a fresh workspace, uploads every layer ZIP, installs each SLD and assembles a SINGLE layer group in manifest order. It prints GetCapabilities and GetMap URLs. Add the capabilities URL to your WMS client and select the group. Existing workspaces are rejected; a failed import can leave a partial new workspace, which an administrator should inspect before cleanup. No existing publication is deleted or replaced.

Use HTTPS for remote servers. If your institution uses a private certificate authority, add its CA certificate to a customized publisher image. TLS verification is not bypassed. The account must have GeoServer REST workspace/store/style publication permissions.

## Manual publication

If REST access is unavailable:

1. Copy and extract every `layers/*.zip` into storage accessible to GeoServer. Keep `.shp`, `.shx`, `.dbf`, `.prj` and `.cpg` companions together.
2. Create a dedicated workspace and a Shapefile store for each dataset. Select UTF-8 character encoding.
3. Publish each feature type, retain native projection and declare **EPSG:3857**. Compute native/geographic bounds from the data.
4. Upload the corresponding `styles/*.sld` and assign it as the layer's default style.
5. Create a SINGLE layer group using `manifest.json` → `theme`. Add layers in `layer_order`, bottom to top, with their corresponding styles. Compute the group's bounds.
6. Test GetCapabilities/GetMap and configure the consuming viewer. Set WMS `BGCOLOR` to the manifest background color, changing `#` to `0x`.

Display **© OpenStreetMap contributors** and link to https://www.openstreetmap.org/copyright in the consuming map. GeoServer layer attribution metadata alone does not guarantee that a viewer displays the required attribution.

## Files and limits

- `manifest.json`: WGS84 bounds, EPSG:3857 CRS, layer order, counts and SHA-256 data/style checksums.
- `layers/*.zip`: regional UTF-8 Shapefiles. Empty layers are omitted and listed in warnings.
- `styles/*.sld` and `palette.json`: WMS profile and source palette.
- `publish.py`, `Dockerfile`, `compose.yml`, `.dockerignore`: independent containerized publisher.
- `LICENSE`: MIT terms for the included publication software, not for OSM data.

The SLD cartography differs from MapLibre in font metrics, label placement, road casing and scale behavior. Buildings and POIs may appear only after zooming in. WMS 1.1.1 with EPSG:4326 uses west,south,east,north; WMS 1.3.0 EPSG:4326 uses south,west,north,east.

Packages default to at most 500,000 features and stop before a Shapefile component reaches 1.8 GB. Oversized UTF-8 text (over 254 bytes) and numeric fields fail explicitly. Trailing spaces/null padding are normalized for DBF compatibility. Large geographic datasets should be split. Updating the source does not change an already published snapshot: export again and publish to a new workspace.

## Türkçe kısa kullanım

ZIP'i çıkarıp klasöründe yukarıdaki Docker komutlarını çalıştırın. `--url` mevcut kurumsal GeoServer adresiniz, `--workspace` yeni bir çalışma alanı, `--username` yayınlama hesabınızdır. `--dry-run` yalnızca paketi kontrol eder. Gerçek çalıştırmada parola gizli olarak sorulur. Kaynak uygulama/veritabanı hedef sunucuya bağlanmaz. Var olan yayınların üzerine yazılmaz. Sonuçta verilen WMS adresini QGIS veya kurumsal harita istemcinize ekleyin ve OpenStreetMap atfını gösterin.
