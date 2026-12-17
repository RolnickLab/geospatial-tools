# geospatial-tools

Python library to search, download and process geospatial data: STAC catalogs (Planetary Computer, Copernicus
CDSE, USGS Landsat), raster and vector utilities.

- **Layout:** package in `src/geospatial_tools/`, tests in `tests/`, scripts in `scripts/`.
- **Environment:** `uv`, driven by the Makefile. `make help` lists the targets, `make install` sets up the dev
    environment.
- **QA:** `make precommit`, `make check-lint`, `make mypy` and `make test` must pass before a commit.
- **Configuration:** `configs/geospatial_tools_ini.yaml` (copy it from the `.example` file). Credentials and tokens
    go in `.env`, never in code.
- **Project knowledge:** [docs/agents/KNOWLEDGE.md](docs/agents/KNOWLEDGE.md) records catalog quirks and known bugs.
    Read it before changing STAC code, and add new quirks to it.
- **Plans:** store plans, specs and tasks in `docs/agents/planning/<subject>/`.
