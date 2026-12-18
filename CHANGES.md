# CHANGES.md

## [Unreleased](https://github.com/RolnickLab/geospatial-tools/tree/main) (latest)

______________________________________________________________________

- Add download functions for known data sources
- Add Copernicus stac catalog
- Add S3 download protocol for Copernicus Catalog
- Update Github-CI
- Add USGS Landsat 8/9 STAC search (paused, downloads not implemented)
- Update makefile tooling to lab-advanced-template makefile 2.1.0
- Remove `pylint` from linting tooling
- Remove unused `isort`, `black` and `pyment` dev dependencies
- Align pre-commit config with template
- Replace project agent instructions with a short `AGENTS.md`
- Update makefile tooling to lab-advanced-template makefile 2.2.1
- Update makefile tooling to lab-advanced-template makefile 2.4.1
- Import lab-starter-skills 1.2.1 as `gis-tools-*` skills, shared with other agents through `.agents/skills`
- Develop on Python 3.14 and support Python 3.13 to 3.15
- Run CI tests on Python 3.13, 3.14 and 3.15
- Upgrade locked dependencies that lacked Python 3.15 wheels (including pandas 3, numpy 2.5, pillow 13)
- Add Dependabot config for weekly `uv` and GitHub Actions updates
- Publish gh-pages on version tags instead of every push to `main`
- Replace mypy with ty for type checking
- Fix STAC search ignoring `0` limits and some Sentinel-2 product search settings
- Copernicus credentials prompt logs an error instead of crashing in notebooks

## [0.2.1](https://github.com/RolnickLab/geospatial-tools/tree/0.2.1) (2025-09-17)

______________________________________________________________________

- Security update for dependencies (Pillow)

## [0.2.0](https://github.com/RolnickLab/geospatial-tools/tree/0.2.0) (2025-09-17)

______________________________________________________________________

- Refactor the stac.py module to extract logic that belongs more in raster.py
- Update the makefile
- Update the project dependencies
- Add new QA tools : `autoflake`, `autopep8` and `ruff`

## [0.1.3](https://github.com/RolnickLab/geospatial-tools/tree/0.1.3) (2024-09-23)

______________________________________________________________________

- Convert project to use `nox` instead of `tox` for cluster storage optimization.

## [0.1.2](https://github.com/RolnickLab/geospatial-tools/tree/0.1.2) (2024-09-23)

______________________________________________________________________

- Fix `docformatter` with missing extra dependency for use with `pyproject.toml`

## [0.1.1](https://github.com/RolnickLab/geospatial-tools/tree/0.1.1) (2024-09-20)

______________________________________________________________________

- Fix `black` dependency that was not correctly setup in dev dependency group

## [0.1.0](https://github.com/RolnickLab/geospatial-tools/tree/0.1.0) (2024-09-20)

______________________________________________________________________

- Add `resample_tiff_raster.py` script
- Implement functions for clipping and reprojecting raster images
- Implement vector functions for grid creation
- Implement vector functions for spatial selection and spatial joins
- Implement functions to help manage and automate `pystac` API and client
- Implement functions and scripts to search for and process Sentinel 2 products from
    Microsoft's Planetary Computer
- Add examples of the above in Jupyter notebook formats
- Add tests and notebook tests
