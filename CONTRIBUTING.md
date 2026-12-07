# Contributing to MapRelay

Before contributing, read the [Türkçe guide](README.md) or the [English guide](README.en.md), along with [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Contributions must be original work or compatible licensed material with provenance. Do not introduce source code, palettes or assets from unlicensed projects.

Use Docker Engine/Desktop with Compose v2. No host Python, Node.js, PostgreSQL, GDAL or osm2pgsql installation is part of the supported workflow.

1. Create a topic branch for one change.
2. Add a focused test for meaningful behavior changes. Keep data fixtures small and synthetic; never commit institutional records or credentials.
3. Run `docker compose build test` and `docker compose run --rm test`.
4. Run `docker compose run --rm test ruff check server geoserver pipeline tools tests`.
5. For UI changes, import a small region and run `docker compose run --rm --build browser-test`.
6. Update both README languages when commands, defaults or user-visible behavior change.
7. Open a pull request explaining the problem, result and verification. A maintainer can merge after review.

The runtime image uses a non-root user and immutable application files. Theme changes belong in the theme volume. Keep SQL identifiers allowlisted or safely quoted, enforce export bounds and limits, and keep credentials out of manifests, logs and examples.

By submitting a contribution you agree to license it under the project's MIT license. Third-party contributions must retain their applicable notices.
