FROM python:3.12-slim-trixie AS source
WORKDIR /src
COPY vendor/libredwg.tar.xz .
RUN echo '0be320387464f1ef272cd0fdfe89ef3cebe2f9e01de53371a98e4baf6e7784ac  libredwg.tar.xz' | sha256sum -c - && \
    python -m tarfile -e libredwg.tar.xz .
FROM golang:1.25 AS build
WORKDIR /src
COPY --from=source /src/libredwg-0.15/ .
RUN \
    ./configure CFLAGS="-O1" --disable-shared --disable-bindings --disable-json --disable-werror --disable-write && \
    make -j3 -C src && make -C programs dwg2dxf && strip programs/dwg2dxf

FROM python:3.12-slim-trixie AS runtime
RUN --mount=type=bind,source=vendor/db,target=/db pip install --no-cache-dir --no-index --find-links=/db psycopg psycopg-binary minio
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY services/shared/schema.sql ./
ENTRYPOINT ["python", "worker.py"]

FROM runtime AS spatial
RUN --mount=type=bind,source=vendor/wheels,target=/wheels pip install --no-cache-dir --no-index --find-links=/wheels shapely==2.1.2
COPY services/shared/rooms.py services/shared/topology.py services/shared/building.py services/shared/room_types.py services/shared/automation.py services/shared/zoning.py services/shared/hierarchy.py services/shared/storeys.py services/shared/vertical.py services/shared/facade_match.py ./

FROM spatial AS api
COPY services/shared/jobs.py services/api/*.py ./
USER 65532
ENTRYPOINT ["python", "api.py"]

FROM runtime AS parser
COPY --from=build /src/programs/dwg2dxf /usr/local/bin/
RUN --mount=type=bind,source=vendor/wheels,target=/wheels pip install --no-cache-dir --no-index --find-links=/wheels ezdxf==1.4.3
COPY services/shared/*.py services/parser/*.py ./
USER 65532
CMD ["parser"]

FROM runtime AS geometry
RUN --mount=type=bind,source=vendor/wheels,target=/wheels pip install --no-cache-dir --no-index --find-links=/wheels shapely==2.1.2
COPY services/shared/*.py services/geometry/*.py ./
USER 65532
CMD ["geometry"]

FROM spatial AS recognition
COPY services/shared/jobs.py services/recognition/*.py ./
USER 65532
