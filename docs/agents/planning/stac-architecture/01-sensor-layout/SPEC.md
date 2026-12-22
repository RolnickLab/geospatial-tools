# SPEC: Stage 01, Sensor Layout

## 1. Overview

- **Goal:** Move STAC sensor search modules up from catalog subpackages to `src/geospatial_tools/stac/`, split Planetary Computer Sentinel-2 batch workflows into `src/geospatial_tools/stac/sentinel_2_best_products.py`, and update all callers, tests, scripts, notebooks, docs, and `CHANGES.md` with zero behavior change.
- **Problem Statement:** Sensor classes are currently nested under provider subpackages (`stac/planetary_computer/`, `stac/usgs_landsat/`) and `sentinel_2.py` mixes `Sentinel2Search` with PC-specific batch workflows (`BestProductsForFeatures`, `download_and_process_sentinel2_asset`), blocking multi-catalog sensor support (stages 02 and 05) and forcing `product-download` stage 02 onto obsolete module paths.

## 2. Requirements

### Functional Requirements

- [ ] FR-1: Relocate sensor modules with unchanged runtime behavior:
    - `stac/planetary_computer/sentinel_1.py` -> `stac/sentinel_1.py` (`Sentinel1Search`).
    - `stac/planetary_computer/sentinel_3.py` -> `stac/sentinel_3.py` (`Sentinel3Search`).
    - `stac/usgs_landsat/landsat.py` -> `stac/landsat.py` (`AbstractLandsat`, `Landsat8Search`, `Landsat9Search`).
- [ ] FR-2: Split `stac/planetary_computer/sentinel_2.py` into two modules and remove the original file:
    - `stac/sentinel_2.py` exports `Sentinel2Search` (and module `LOGGER`) with only the imports it needs.
    - `stac/sentinel_2_best_products.py` exports `BestProductsForFeatures`, `sentinel_2_complete_tile_search`, `find_best_product_per_s2_tile`, `_get_best_product_id_for_each_grid_tile`, `write_best_product_ids_to_dataframe`, `write_results_to_file`, and `download_and_process_sentinel2_asset` (and module `LOGGER`) with only the imports they need.
- [ ] FR-3: Remove `AbstractLandsat`, `Landsat8Search`, and `Landsat9Search` imports and `__all__` entries from `stac/usgs_landsat/__init__.py`; keep catalog `auth.py` and `constants.py` modules and re-exports intact across `stac/planetary_computer/`, `stac/copernicus/`, and `stac/usgs_landsat/`.
- [ ] FR-4: Keep `stac/__init__.py` empty and `stac/core.py` completely unchanged.
- [ ] FR-5: Update imports and mock patch targets across tests (`tests/test_planetary_computer_sentinel1.py`, `tests/test_planetary_computer_sentinel2.py`, `tests/test_planetary_computer_sentinel3.py`, `tests/test_usgs_landsat.py`, `tests/test_usgs_landsat_landsat_integration.py`), keeping existing test filenames.
- [ ] FR-6: Update imports in `scripts/sentinel_2_search_and_process/product_search.py` and `scripts/sentinel_2_search_and_process/download_and_process.py`.
- [ ] FR-7: Update imports in `notebooks/planetary_computer_sentinel2_exploration.ipynb` and `tests/test_notebooks/test_planetary_computer_sentinel2.ipynb`, and update saved logger output names in `tests/test_notebooks/test_planetary_computer_sentinel2.ipynb` from `geospatial_tools.stac.planetary_computer.sentinel_2` to `geospatial_tools.stac.sentinel_2_best_products`.
- [ ] FR-8: Update `docs/agents/KNOWLEDGE.md` (`stac/planetary_computer/sentinel_1.py` -> `stac/sentinel_1.py`) and add one concise breaking-change line under `[Unreleased]` in `CHANGES.md`.

### Non-Functional Requirements

- **Performance:** Keeping `stac/__init__.py` empty ensures importing lightweight catalog constants (e.g. `geospatial_tools.stac.copernicus.constants`) does not eagerly import `geopandas`, `pystac_client`, or `planetary_computer`.
- **Security:** No authentication, token handling, or network behavior changes; `copernicus/auth.py` and `usgs_landsat/auth.py` remain untouched.
- **Maintainability & QA:** `make ty`, `make check-lint`, `make precommit`, and offline unit tests pass with zero warnings or errors; total PR stays under 400 counted lines.

## 3. Technical Constraints & Assumptions

- Existing stack: Python 3.13-3.15 (`uv`), `pytest`, `nbval`, `ty`, `ruff`, `docformatter`, `flynt`, `mdformat`, `pre-commit`.
- `stac/core.py` must not move or change in stage 01 (unit tests patch `geospatial_tools.stac.core.*`).
- `docs/properdocs/scripts/gen_ref_pages.py` auto-discovers Python modules under `src/`; no manual API reference pages require editing.
- Offline validation runs unit tests (`-m "not integration and not online"`); live STAC integration tests and `nbval` notebook runs require network access (and credentials for Copernicus notebooks).

## 4. Acceptance Criteria

- [ ] AC-1: Importing `Sentinel1Search` from `geospatial_tools.stac.sentinel_1`, `Sentinel2Search` from `geospatial_tools.stac.sentinel_2`, `Sentinel3Search` from `geospatial_tools.stac.sentinel_3`, `AbstractLandsat`/`Landsat8Search`/`Landsat9Search` from `geospatial_tools.stac.landsat`, and `BestProductsForFeatures`/`download_and_process_sentinel2_asset`/`find_best_product_per_s2_tile`/`sentinel_2_complete_tile_search`/`write_best_product_ids_to_dataframe`/`write_results_to_file` from `geospatial_tools.stac.sentinel_2_best_products` all succeed.
- [ ] AC-2: Importing any of `geospatial_tools.stac.planetary_computer.sentinel_1`, `geospatial_tools.stac.planetary_computer.sentinel_2`, `geospatial_tools.stac.planetary_computer.sentinel_3`, or `geospatial_tools.stac.usgs_landsat.landsat` raises `ModuleNotFoundError`.
- [ ] AC-3: `geospatial_tools.stac.usgs_landsat` does not expose `AbstractLandsat`, `Landsat8Search`, or `Landsat9Search`, while its auth and constants symbols remain importable alongside `stac.planetary_computer` and `stac.copernicus` constants.
- [ ] AC-4: `geospatial_tools.stac.sentinel_2` does not expose `BestProductsForFeatures` or `download_and_process_sentinel2_asset`, and `src/geospatial_tools/stac/__init__.py` remains empty.
- [ ] AC-5: `git diff` confirms `src/geospatial_tools/stac/core.py` has zero changes, and all offline unit tests pass (`tests/test_stac_layout.py`, `tests/test_planetary_computer_sentinel{1,2,3}.py`, `tests/test_usgs_landsat.py`, plus the rest of the offline test suite).
- [ ] AC-6: Repo-wide grep over `src/`, `tests/`, `scripts/`, `notebooks/`, and `docs/` (excluding `docs/agents/planning/`) finds zero remaining references to `stac.planetary_computer.sentinel_1`, `stac.planetary_computer.sentinel_2`, `stac.planetary_computer.sentinel_3`, `stac.usgs_landsat.landsat`, or `stac/planetary_computer/sentinel_1.py`.
- [ ] AC-7: `CHANGES.md` contains one new line under `[Unreleased]` noting the sensor-first STAC module move and `sentinel_2_best_products` split.
- [ ] AC-8: `make ty`, `make check-lint`, and `make precommit` exit 0.

## 5. Dependencies

- Internal modules consumed by moved sensor wrappers: `geospatial_tools.stac.core`, `geospatial_tools.stac.planetary_computer.constants`, `geospatial_tools.stac.usgs_landsat.constants`, `geospatial_tools.stac.utils`, `geospatial_tools.geotools_types`, `geospatial_tools.utils`, `geospatial_tools.vector`.
- Downstream stages depending on this spec: stage 02 (`sentinel2-multi-catalog`) and `product-download` stage 02.

## 6. Out of Scope

- Any behavior change to `Sentinel1Search`, `Sentinel2Search`, `Sentinel3Search`, `AbstractLandsat`, `Landsat8Search`, `Landsat9Search`, `BestProductsForFeatures`, or `download_and_process_sentinel2_asset`.
- Any change to `src/geospatial_tools/stac/core.py` or download logic.
- Adding `catalog_name`, common band names, or Copernicus filters (stage 02).
- Renaming existing test files (deferred to stages 02 and 05).
- Editing historical completed/active planning docs under `docs/agents/planning/`.

## 7. Verification Plan

Ordered to match `DESIGN.md` Section 4 steps:

1. **Step 1 (Red):** Run `uv run pytest tests/test_stac_layout.py` before moving any files; expect failure on new-path imports and old-path removal assertions (AC-1 to AC-4).
2. **Step 2 (Move `sentinel_1`, `sentinel_3`, `landsat`):** Run `uv run pytest tests/test_planetary_computer_sentinel1.py tests/test_planetary_computer_sentinel3.py tests/test_usgs_landsat.py tests/test_usgs_landsat_constants.py -m "not integration and not online"`; expect all unit tests pass (AC-1, AC-2, AC-3, AC-5).
3. **Step 3 (Split `sentinel_2`):** Run `uv run pytest tests/test_stac_layout.py tests/test_planetary_computer_sentinel2.py -m "not integration and not online"`; expect `test_stac_layout.py` and `BestProductsForFeatures` unit tests to turn Green (AC-1 to AC-5).
4. **Step 4 (Scripts, notebooks, docs, `CHANGES.md`, full QA):**
    - Run `uv run pytest -m "not integration and not online"` (AC-5).
    - Run `git diff --name-only HEAD -- src/geospatial_tools/stac/core.py` and confirm empty output (AC-5).
    - Run repo-wide grep over `src/`, `tests/`, `scripts/`, `notebooks/`, and `docs/` (excluding `docs/agents/planning/`) for old paths and expect zero matches (AC-6).
    - Inspect `CHANGES.md` `[Unreleased]` entry (AC-7).
    - Run `make ty`, `make check-lint`, and `make precommit` and expect exit 0 (AC-8).

______________________________________________________________________

## Pre-Approval Checklist (complete before user sign-off)

- [x] SPEC stored at `docs/agents/planning/stac-architecture/01-sensor-layout/SPEC.md`, next to `DESIGN.md`
- [x] All functional/non-functional requirements are measurable and falsifiable
- [x] Every AC has a clear pass/fail state
- [x] Every AC maps to at least one step in the Verification Plan
- [x] No implementation code or stubs beyond shared contracts (interface signatures, schemas, data formats)
- [ ] User has explicitly approved this SPEC before implementation begins
