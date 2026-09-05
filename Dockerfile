FROM python:3.12-slim-bookworm AS dependencies
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --no-create-home app && mkdir /state /cache /exports && chown app:app /state /cache /exports

FROM dependencies AS source
COPY server/ server/
COPY styles/ styles/
COPY web/ web/
COPY pipeline/ pipeline/
COPY geoserver/ geoserver/
COPY tools/ tools/
COPY LICENSE THIRD_PARTY_NOTICES.md ./

FROM dependencies AS tools
USER root
RUN apt-get update && apt-get install -y --no-install-recommends osm2pgsql osmium-tool gdal-bin postgresql-client ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=source /app /app
CMD ["python", "tools/export_geoserver.py", "--help"]

FROM tools AS test
COPY requirements-dev.txt pyproject.toml ./
RUN pip install -r requirements-dev.txt
COPY tests/ tests/
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

FROM python:3.12-slim-bookworm AS publisher
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /bundle
COPY geoserver/publish.py /opt/publish.py
COPY LICENSE /opt/LICENSE
USER 10001:10001
ENTRYPOINT ["python", "/opt/publish.py", "--bundle", "/bundle"]

FROM source AS runtime
ENV THEMES_FILE=/state/themes.json CACHE_DIRECTORY=/cache EXPORT_DIRECTORY=/exports
USER 10001:10001
EXPOSE 8099
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD python -c "import json,urllib.request; r=json.load(urllib.request.urlopen('http://127.0.0.1:8099/health',timeout=4)); assert r['database']=='enabled'"
CMD ["python", "server/entrypoint.py"]
