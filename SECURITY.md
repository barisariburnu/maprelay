# Security policy

MapRelay 1.x is the currently maintained development line. Report suspected vulnerabilities privately through the repository's private security reporting feature when enabled. If it is not available, contact the repository owner privately; do not include exploit details, credentials or institutional datasets in a public issue.

Provide the affected version, reproduction steps, impact and a minimal sanitized example. There is no guaranteed response-time SLA.

The application is an operator tool without built-in authentication. The default listener binds to localhost; the database has no published host port. For team use, deploy behind an authenticated TLS reverse proxy and restrict export/theme routes to operators. The app runs as a non-root user with read-only application files. Do not expose the optional test GeoServer to the public internet.

Keep `.env` private and use unique passwords. Public map clients should use the destination WMS rather than the operator interface. Shapefile export is read-only against the source, but import requires database creation privileges. The Compose database account is intended for a dedicated instance; separate read/write database roles when hardening an institutional deployment.
