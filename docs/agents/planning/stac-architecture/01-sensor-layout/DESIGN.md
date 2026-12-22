# Formal Design: Stage 01, Sensor Layout

## 1. 🎯 Scope & Context

STAC sensor search classes currently live under catalog-specific subpackages (`stac/planetary_computer/sentinel_{1,2,3}.py` and `stac/usgs_landsat/landsat.py`), and `sentinel_2.py` bundles `Sentinel2Search` together with Planetary Computer-specific tile selection (`BestProductsForFeatures`) and download/merge/reproject helpers (`download_and_process_sentinel2_asset`). This catalog-first layout blocks multi-catalog sensor support in stages 02 and 05 and forces `product-download` stage 02 to target obsolete paths. Stage 01 must reorganize these modules into a sensor-first layout with zero behavior change, keep `stac/core.py` untouched (existing unit tests patch it), break old sensor import paths cleanly with one `CHANGES.md` entry, and fit in a single PR well under the 400-line target.

## 2. 🧠 Architectural Approach (Trade-offs & Strategy)

### File tree change

```diff
 src/geospatial_tools/stac/
   __init__.py                                      # stays empty (no eager imports)
   core.py                                          # unchanged (tests patch it)
   utils.py                                         # unchanged
+  sentinel_1.py                                    # moved from planetary_computer/
+  sentinel_2.py                                    # Sentinel2Search only (split from planetary_computer/)
+  sentinel_2_best_products.py                      # BestProductsForFeatures + helpers + download_and_process_sentinel2_asset
+  sentinel_3.py                                    # moved from planetary_computer/
+  landsat.py                                       # moved from usgs_landsat/
   copernicus/
     __init__.py                                    # unchanged (constants only)
     auth.py
     constants.py
   planetary_computer/
     __init__.py                                    # unchanged (constants only)
     constants.py
-    sentinel_1.py
-    sentinel_2.py
-    sentinel_3.py
   usgs_landsat/
     __init__.py                                    # remove AbstractLandsat, Landsat8Search, Landsat9Search re-exports
     auth.py
     constants.py
-    landsat.py
```

### Import and dependency flow change

```diff
 Callers (tests, scripts, notebooks)
-  ├─ geospatial_tools.stac.planetary_computer.sentinel_1  ──▶ Sentinel1Search
-  ├─ geospatial_tools.stac.planetary_computer.sentinel_2  ──▶ Sentinel2Search, BestProductsForFeatures, download_and_process_sentinel2_asset
-  ├─ geospatial_tools.stac.planetary_computer.sentinel_3  ──▶ Sentinel3Search
-  └─ geospatial_tools.stac.usgs_landsat[.landsat]         ──▶ AbstractLandsat, Landsat8Search, Landsat9Search
+  ├─ geospatial_tools.stac.sentinel_1                     ──▶ Sentinel1Search              ──▶ stac.core, stac.planetary_computer.constants
+  ├─ geospatial_tools.stac.sentinel_2                     ──▶ Sentinel2Search              ──▶ stac.core, stac.planetary_computer.constants
+  ├─ geospatial_tools.stac.sentinel_2_best_products       ──▶ BestProductsForFeatures, ... ──▶ stac.core, stac.planetary_computer.constants, vector
+  ├─ geospatial_tools.stac.sentinel_3                     ──▶ Sentinel3Search              ──▶ stac.core, stac.planetary_computer.constants
+  └─ geospatial_tools.stac.landsat                        ──▶ AbstractLandsat, Landsat8/9  ──▶ stac.core, stac.usgs_landsat.constants
```

- **Strategy (Sensor-first package layout + Single Responsibility split):** Promote sensor wrappers to top-level `geospatial_tools.stac.<sensor>` modules while leaving catalog-specific `auth.py` and `constants.py` inside catalog subpackages (`planetary_computer/`, `copernicus/`, `usgs_landsat/`). Split the 619-line `sentinel_2.py` along its natural seam: `Sentinel2Search` (lines 28-142, STAC query wrapper) goes to `stac/sentinel_2.py`, and `BestProductsForFeatures`, its tile-search helpers, and `download_and_process_sentinel2_asset` (lines 144-619, PC-specific batch workflows) go to `stac/sentinel_2_best_products.py`.
- **Supporting principles:** Separation of Concerns and Single Responsibility (sensor search interface decoupled from PC batch workflow and from catalog-specific auth/constants); YAGNI (do not introduce new abstractions or alter `StacSearch` during a structural move).
- **Empty `stac/__init__.py` (confirmed):** Keep `src/geospatial_tools/stac/__init__.py` empty rather than re-exporting sensor classes. Re-exporting would trigger eager imports of `geopandas`, `pystac_client`, and `planetary_computer` whenever any lightweight submodule (such as `stac.copernicus.constants`) is imported, and would duplicate pages in `docs/properdocs/scripts/gen_ref_pages.py`.
- **Keep existing test filenames (confirmed):** Update imports and patch targets inside `tests/test_planetary_computer_sentinel{1,2,3}.py` and `tests/test_usgs_landsat*.py` without renaming those test files in stage 01, keeping diffs minimal and preserving git history; rename sensor test files in stage 02/05 when multi-catalog tests are added.
- **Rejected alternative: compatibility shims / deprecation re-exports in old module paths.** Keeping stub modules in `planetary_computer/sentinel_*.py` and `usgs_landsat/landsat.py` would leave duplicate import paths, complicate `gen_ref_pages.py` docs, and obscure stale caller references. `PLAN.md` §3 explicitly permits breaking old import paths with one `CHANGES.md` entry.
- **Accepted trade-offs:** Downstream scripts or notebooks outside this repository that import old paths will break on upgrade and must update imports; in exchange, the codebase has a single canonical sensor path before stage 02 and `product-download` stage 02 begin.

## 3. 🛡️ Verification & Failure Modes (FMEA)

### Test Strategy

- **Tracer-bullet Red test (written first):** Create `tests/test_stac_layout.py` asserting:
    1. All canonical sensor and best-product symbols are importable from their new `geospatial_tools.stac.*` modules.
    2. Old sensor modules (`stac.planetary_computer.sentinel_{1,2,3}`, `stac.usgs_landsat.landsat`) raise `ModuleNotFoundError`, and `stac.usgs_landsat` no longer exports `AbstractLandsat`, `Landsat8Search`, or `Landsat9Search`.
    3. `stac.sentinel_2` does not expose `BestProductsForFeatures` or `download_and_process_sentinel2_asset`.
    4. Catalog constants and auth subpackages (`stac.planetary_computer`, `stac.copernicus`, `stac.usgs_landsat`) remain importable.
- **Unit test suite (`make test`):** Existing unit tests for `Sentinel1Search`, `Sentinel2Search`, `BestProductsForFeatures`, `Sentinel3Search`, `AbstractLandsat`, `Landsat8Search`, `Landsat9Search`, and `StacSearch` pass unchanged in behavior after updating imports and the `find_best_product_per_s2_tile` patch target in `tests/test_planetary_computer_sentinel2.py`.
- **Static & formatting QA:** `make ty`, `make check-lint`, and `make precommit` pass across `src/`, `tests/`, and `scripts/` (verifying zero unresolved imports, including in `scripts/sentinel_2_search_and_process/`).
- **Notebook & docs consistency:** Verify `notebooks/planetary_computer_sentinel2_exploration.ipynb` and `tests/test_notebooks/test_planetary_computer_sentinel2.ipynb` import from `geospatial_tools.stac.sentinel_2_best_products` and have updated logger names in saved test-notebook outputs; verify no stale old-path references remain outside historical planning docs (`docs/agents/planning/`).

### Known Risks

- **Broken mock patch target:** `tests/test_planetary_computer_sentinel2.py:61` patches `"geospatial_tools.stac.planetary_computer.sentinel_2.find_best_product_per_s2_tile"`. Splitting `BestProductsForFeatures` without updating this target causes `AttributeError` or silent mock bypass. Mitigated by updating the patch path to `geospatial_tools.stac.sentinel_2_best_products.find_best_product_per_s2_tile` in the same step as the split.
- **Logger name change in `nbval` notebook tests:** `sentinel_2_best_products.py` uses `create_logger(__name__)`, so logged lines change from `[geospatial_tools.stac.planetary_computer.sentinel_2]` to `[geospatial_tools.stac.sentinel_2_best_products]`. Saved outputs in `tests/test_notebooks/test_planetary_computer_sentinel2.ipynb` (lines 1882-2184) contain the old logger name and would fail `nbval` diff checks unless updated.
- **Residual references in scripts or docs:** `scripts/sentinel_2_search_and_process/*.py` are checked by `ty` (`pyproject.toml` includes `scripts`) but not executed by unit tests; `docs/agents/KNOWLEDGE.md` references `stac/planetary_computer/sentinel_1.py`. Mitigated by a repo-wide grep check in the final validation step.
- **Live catalog external dependencies:** Integration tests (`@pytest.mark.integration`) and `nbval` notebook runs hit external STAC endpoints (Planetary Computer, USGS); unit tests and `test_stac_layout.py` run offline with no network or credentials required.
- **Security surface:** No auth flows, credential handling, network calls, or input validation logic are modified in stage 01; `copernicus/auth.py` and `usgs_landsat/auth.py` stay untouched at their existing paths.

## 4. 📋 Granular Implementation Steps

1. **Add layout contract tests (Red):** Create `tests/test_stac_layout.py` encoding the new sensor module paths, the `sentinel_2` vs `sentinel_2_best_products` split, and removal of old sensor paths/re-exports; confirm it fails against the current layout.
2. **Move `sentinel_1.py`, `sentinel_3.py`, and `landsat.py` up to `stac/`:** Relocate the three sensor modules, remove sensor re-exports from `stac/usgs_landsat/__init__.py`, and update imports in `tests/test_planetary_computer_sentinel1.py`, `tests/test_planetary_computer_sentinel3.py`, `tests/test_usgs_landsat.py`, and `tests/test_usgs_landsat_landsat_integration.py`.
3. **Split `sentinel_2.py` into `stac/sentinel_2.py` and `stac/sentinel_2_best_products.py`:** Move `Sentinel2Search` to `stac/sentinel_2.py` and `BestProductsForFeatures`, its helpers, and `download_and_process_sentinel2_asset` to `stac/sentinel_2_best_products.py` with minimal per-module imports; remove old `stac/planetary_computer/sentinel_2.py`; update `tests/test_planetary_computer_sentinel2.py` imports and `find_best_product_per_s2_tile` patch target (turns `test_stac_layout.py` and unit suite Green).
4. **Update scripts, notebooks, docs, and `CHANGES.md`:** Update imports in `scripts/sentinel_2_search_and_process/{product_search,download_and_process}.py`, `notebooks/planetary_computer_sentinel2_exploration.ipynb`, and `tests/test_notebooks/test_planetary_computer_sentinel2.ipynb` (including saved logger output names), update the `sentinel_1.py` path in `docs/agents/KNOWLEDGE.md`, add one breaking-change line to `CHANGES.md`, and run full QA (`make test`, `make ty`, `make check-lint`, `make precommit`, plus stale-import grep).

## 5. ⏭️ Next Step

> Shall I proceed to Phase 2: SPEC creation?
