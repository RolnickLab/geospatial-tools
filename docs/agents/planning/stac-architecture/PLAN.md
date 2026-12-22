# PLAN: Sensor-first STAC architecture

## 1. Problem & Why

Users must know which catalog hosts a sensor and how that catalog names bands and filters. There is also no clean way to assemble STAC items either by product (stacking per-band downloads, including mixed resolutions) or by cube (mosaicking scenes across UTM zones into a grid and timeseries, which snowgalileo and later projects need).

## 2. Outcome & Success Criteria

- [ ] Sentinel-2 and Landsat 8/9: sensor product/level, dates and area are enough; `catalog_name` is optional.
- [ ] The same canonical band names (`RED`, `NIR`, etc.) work on every supported catalog and appear consistently in assembled outputs.
- [ ] Raw files stay on disk alongside local STAC item sidecars; assembly (by product or by cube) writes COG or Zarr outputs with local STAC item sidecars and stays compatible with downstream PyTorch `Dataset`/`DataLoader` and TorchGeo workflows.
- [ ] Snowgalileo's Sentinel-2 bands (including its 7-day timeseries), rebuilt from STAC, match its existing cubes within a tolerance set in stage 03.

## 3. Constraints

- **The product-download plan owns how files are transferred** (`docs/agents/planning/product-download/`, worktree `new_download_tools`): tool choice, auth, file layout, local sidecar STAC items, error behavior. This plan owns sensor classes, catalog defaults, canonical band and filter names, and product/cube assembly (`TargetGrid`, mosaic, timeseries).
- Old import paths may break; `CHANGES.md` gets one line.
- Default catalog: Planetary Computer for Level-2; Copernicus for Sentinel-2 Level-1; USGS M2M for Landsat Level-1 (CDSE blocks `landsat-c2-l1-oli-tirs` downloads for general accounts, `product-download` TASK-010 / TASK-011).
- An unsupported product/catalog pair or unavailable band for a level (e.g. `SCL` on L1C) raises an error; never switch catalog or drop bands silently.
- **Target end-state (pending `product-download` and stage 03 findings):** retire `Asset` / `AssetSubItem` in favor of `pystac.Item` + `odc-stac`, outputting COGs (by-product / single-date, TorchGeo `RasterDataset`-ready) and Zarr stores (timeseries cubes with configurable chunking and CF `spatial_ref` CRS for PyTorch `DataLoader`), with local sidecar `pystac.Item` JSONs for both downloaded raw products and processed outputs (`derived_from` provenance links).
- Keep `geospatial-tools` ML-framework-agnostic: no `torch` or `torchgeo` dependencies in this library; interoperability comes from standard COG, CF-annotated Zarr, and valid `pystac.Item` JSONs (compatible with future `stac-geoparquet` bulk indexing).
- Target about 400 counted lines per PR (800 recommended limit, 1200 cap).

## 4. Non-goals

- Any change to download code, before or after the download decision.
- Custom or local STAC catalog publishing. A catalog of our own outputs is already drafted in `add-project-persistance/`.
- Snowgalileo's 308-band layout, cube filenames and model code.
- Radiometric preprocessing in the library (e.g. Sentinel-2 PB 04.00 -1000 offset), Sentinel-1 terrain correction, and temporal reductions/composites (time stacks `(time, y, x)` are in scope; temporal aggregations like median or least-cloudy composites stay in caller scripts).

## 5. Stages

| #   | Slug                      | Goal                                                                                                                                                                                                                                         | Done when                                                                                                                                        | Depends on                               | Status |
| --- | ------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------- | ------ |
| 01  | sensor-layout             | Move `sentinel_1.py`, `sentinel_2.py`, `sentinel_3.py`, `landsat.py` up to `stac/`; split `BestProductsForFeatures` and `download_and_process_sentinel2_asset` into `sentinel_2_best_products.py`; update imports, tests, scripts, notebooks | All tests, `ty`, lint and pre-commit pass with no behavior change                                                                                | -                                        | active |
| 02  | sentinel2-multi-catalog   | Add sensor-level `product` (`L1C`/`L2A`), optional `catalog_name`, canonical band resolution, and fixed CDSE filters (`grid:code` with `MGRS-` prefix, `statistics.nodata`, CQL2 check)                                                      | Same L2A query returns scenes and resolves `RED` to the right asset key on both PC and CDSE; L1C queries CDSE                                    | 01                                       | later  |
| 03  | grid-assembly-trial       | Time-boxed trial (no `src/` code) on one snowgalileo cell and date (S2 L1C): compare `odc-stac` (by-product and by-cube on local sidecar items), snowgalileo mosaic code, and `rslearn` (benchmark only)                                     | Short `RESEARCH.md` records pixel match, CDSE `proj:`/`nodata` behavior, glue needed and chosen tool for stage 04                                | parallel-ok (uses spike or manual files) | later  |
| 04  | product-and-cube-assembly | Add `TargetGrid` (CRS, transform, shape) and two assembly modes over `pystac.Item`s: by-product (per-item band stack) and by-cube (UTM-crossing mosaic + `(time, y, x)` timeseries)                                                          | Single-item mixed-res stack works and multi-date scenes across two UTM zones land on one `TargetGrid` with preserved dtype/nodata and band names | 03 (and 02 for canonical band names)     | later  |
| 05  | landsat-multi-catalog     | Landsat 8/9 sensor API: Level-2 from PC, Level-1 from USGS M2M (search on the USGS STAC, download through `product-download`); decide L8/L9 unification at stage 05 DESIGN                                                                   | Both levels search, download and assemble onto a `TargetGrid`                                                                                    | 02, 04, `product-download` 02            | later  |
| 06  | snowgalileo-proof         | Rebuild snowgalileo's Sentinel-2 7-day timeseries bands for one cell and window; apply the -1000 offset in the proof script                                                                                                                  | Rebuilt cube matches existing snowgalileo cube within the tolerance set in stage 03                                                              | 04, `product-download` 02                | later  |

Estimates (counted lines): 01 ~50-150 lines (mostly moves/import updates, 1 PR); 02 ~250-400 lines (1 PR); 03 docs/spike only (0 counted lines); 04 ~300-500 lines (1 PR, re-estimated after 03); 05 ~250-400 lines (1 PR); 06 ~100-200 lines (proof script).

## 6. Stage Contracts

### 01 → 02

- **01 provides:** sensor modules at `geospatial_tools.stac.{sentinel_1,sentinel_2,sentinel_3,landsat}`; `sentinel_2_best_products.py` holding `BestProductsForFeatures`, its helpers, and `download_and_process_sentinel2_asset`; catalog subpackage `__init__.py` re-exports of moved sensor classes removed (breaking old paths cleanly per §3).
- **02 requires of 01:** no behavior change; `stac/core.py` keeps its module path because tests patch it.
- **Frozen:** sensor module paths (`geospatial_tools.stac.sentinel_2.Sentinel2Search`, etc.); `stac/__init__.py` stays empty (no eager sensor re-exports).
- **Open:** none for stage 01.

### 01 → `product-download` stage 02

- **01 provides:** final sensor module paths merged to `main` before `product-download` stage 02 edits `src/`.

### 02 → `product-download` stage 02

- **02 provides:** `search()` returns `list[pystac.Item]`; sensor exposes band resolution mapping canonical band names (and optional target resolution) to catalog-specific STAC asset keys, raising on unsupported bands for that level/catalog. Canonical band names are project-wide StrEnums mapped to each catalog's asset-key enum (requested by `product-download` 2026-12-22); `download_items` takes the resolved keys as a list or a mapping by collection id.
- **Frozen:** `pystac.Item` objects plus resolved STAC asset keys at the search → download boundary (works across baseline, `stac-asset`, or `eodag`).
- **Open:** exact band-resolution method signature (decided in stage 02 DESIGN).

### 02 → 05

- **02 provides:** shared pattern for sensor-level `product` enum, optional `catalog_name`, default-catalog resolution, filter translation, and canonical band resolution.
- **Frozen:** unsupported `(product, catalog)` raises explicitly; never falls back silently.

### `product-download` stage 02 → 04, 05, 06

- **Requires:** raw files on disk plus **local sidecar `pystac.Item` JSONs** with asset hrefs rewritten to local paths, original STAC asset keys preserved, and `proj:*` / `raster:bands` metadata intact. Assembly consumes local `pystac.Item` objects (or plain raster paths if custom rasterio wins stage 03), never the legacy `Asset` class.
- **Frozen:** local `pystac.Item` sidecars as the handoff contract (enables `odc.stac.load()` on local files and keeps the same API if remote streaming is added later).
- **Open:** on-disk directory layout, sidecar filename convention, and remote-href retention in `alternate` (owned by `product-download`).

### 03 → 04

- **03 provides:** `03-grid-assembly-trial/RESEARCH.md` testing `odc-stac` (by-product and by-cube via explicit `GeoBox`), snowgalileo's mosaic code, and optionally `rslearn` (benchmark only), verifying pixel alignment, CDSE L1C/L2A `proj:*` and `nodata` metadata, overlap sort order, and canonical band renaming.
- **Frozen:** if an external tool (`odc-stac` or other) wins, stage 04 is designed around it with user sign-off before implementation.

### 04 → 05, 06

- **04 provides:** `TargetGrid` (exact CRS, transform, shape) and two assembly entry points: by-product (per-item multi-resolution band stack in native CRS, COG output) and by-cube (spatial mosaic across UTM zones + `(time, y, x)` timeseries on `TargetGrid`, COG or Zarr output), each paired with a local sidecar `pystac.Item` JSON (`derived_from` links to source items).
- **Frozen:** exact CRS, transform and shape match to `TargetGrid`; resampling chosen per call (nearest for snowgalileo parity); raw `dtype` (e.g. `uint16`) and `nodata` preserved with no radiometric offset; deterministic overlap priority (caller/sorted item order); canonical band names on output variables; COG outputs carry tiling/overviews/nodata and deterministic date/sensor naming for TorchGeo `RasterDataset`; Zarr outputs expose configurable chunking and CF `spatial_ref` CRS metadata for PyTorch `DataLoader`.

## 7. What waits for `product-download`

- Stages 01 to 04 do not wait on `product-download` stage 02. Stage 03 uses files and sidecars fetched by the download spikes or by hand.
- Stage 05 waits for `product-download` stage 02 (USGS M2M Landsat L1 downloads).
- Stage 06 waits for `product-download` stage 02 for Sentinel-2 L1C HTTPS downloads with local sidecar items.
- Its streaming results (TASK-005) decide whether stage 04 later also accepts remote `pystac.Item`s directly via `odc.stac.load()`.

### Shared stage order (with `product-download`)

| Order | Plan                | Stage                                                                     | Waits for                                     |
| ----- | ------------------- | ------------------------------------------------------------------------- | --------------------------------------------- |
| 1     | `stac-architecture` | 01 sensor-layout                                                          | -                                             |
| 2     | `product-download`  | 02 download-impl (DESIGN may start before 1 merges; `src/` changes after) | `stac-architecture` 01                        |
| 2     | `stac-architecture` | 02 sentinel2-multi-catalog; 03 grid-assembly-trial (parallel-ok)          | 01                                            |
| 3     | `stac-architecture` | 04 product-and-cube-assembly                                              | 03, 02                                        |
| 3     | `product-download`  | 03 subset-impl (path B: native-grid subsets with the same sidecar)        | `product-download` 02, `stac-architecture` 03 |
| 4     | `stac-architecture` | 05 landsat-multi-catalog, 06 snowgalileo-proof                            | 04, `product-download` 02                     |

## 8. Handed off to `product-download`

Recorded in `new_download_tools` (`docs/agents/planning/product-download/`):

- **Local sidecar `pystac.Item` JSONs are a downstream contract requirement** for stage 04 (`odc.stac.load()` for by-product stacking and by-cube mosaicking/timeseries), with original STAC asset keys and `proj:*` / `raster:bands` metadata intact. Target direction retires `Asset` / `AssetSubItem` so `product-download` stage 02 can return local `pystac.Item`s directly rather than maintaining the legacy wrapper.
- **Landsat 8/9 Level-1 on Copernicus (`landsat-c2-l1-oli-tirs`):** searchable, but downloads are reserved for Copernicus Services (HTTP 403 / S3 `AccessDenied`, `product-download` TASK-010); USGS M2M is the raw-file source (TASK-011).
- **Streaming spike note (TASK-005):** record whether CDSE S2 items carry complete `proj:*` and `raster:bands` (`nodata`, `dtype`) metadata for `odc.stac.load()`.
- **`rslearn` overlap:** off `product-download`'s shortlist and parked for ARD; stage 03 here covers cube evaluation so it is not duplicated there.

## 9. Parking Lot

- User-supplied catalogs and `file://` assets, once this repo publishes its own products.
- **Multi-sensor search manifest & cube composer (layer above stages 01-04):** config-driven orchestrator taking project specs (grid/AOI, full date range + window cadence such as 7-day cubes, multi-sensor product/band list, output format) to run sensor searches into an inspectable pre-download `pystac.ItemCollection` manifest, trigger downloads, and assemble aligned cubes per window. Includes a single pydantic job config file (lab-advanced-template style) mapping onto the stateless search, download and assembly parameters (parked here by `product-download` 2026-12-22). Park until stage 06 (`snowgalileo-proof`) runs as a plain script so real edge cases (windowing, missing scenes, HPC sharding) shape the generic API instead of guessing upfront. Links with `add-project-persistance/`.
- **Pre-download search inspection / curation UI:** interactive visualization tool over a pre-download `pystac.ItemCollection` manifest (footprints on map, quicklooks/thumbnails, cloud cover, temporal/spatial overlap) letting users select/unselect items and set overlap priority order before downloading and assembling cubes. Sits cleanly between Layer 1 (search manifest) and Layer 2 (download).
- **GeoParquet (`stac-geoparquet` and vector footprints):** bulk local STAC item indexing (`stac-geoparquet`, shared with `product-download` Parking Lot and `add-project-persistance/`) and vector/tabular ML sample footprints/labels paired with COG/Zarr raster stores. Standard `pystac.Item` sidecars keep migration to `stac-geoparquet` direct.
- Sentinel-1 and Sentinel-3 catalog overrides, plus broken `PlanetaryComputerS3Collection.OLCI_L1B` 404 constant (`product-download` TASK-002).
- Catalog code cleanup in `core.py`, after the download decision: once `product-download` stage 02 extracts transfer logic and retires `Asset` / `AssetSubItem`, `StacSearch` narrows to a pure STAC search client (catalog open, retry `search` / `search_for_date_ranges`, CQL2 `filter`; no eager S3 client or download caches), and sorting/filtering (`sort_results_by_cloud_coverage`, `filter_no_data`) can move to stateless functions on `list[pystac.Item]`, eliminating the stale-cache bugs in `KNOWLEDGE.md`.
- Open `StacSearch` bugs in `KNOWLEDGE.md`: separate PRs.
- Unifying `Landsat8Search` and `Landsat9Search` into `LandsatSearch(platforms=...)` (revisit in stage 05 DESIGN).

## 10. Open Questions

- [ ] Which snowgalileo cell, date (and 7-day window), and pixel tolerance for stages 03 and 06? (owner: user, blocks: 03, 06)
- [ ] Does snowgalileo's 7-day timeseries expect a `(time, y, x)` stack of per-date mosaics, or a single reduced 7-day composite? (owner: user, blocks: 03, 06)
- [x] Can CDSE `landsat-c2-l1-oli-tirs` be downloaded over HTTPS/S3, or is it federated/restricted? Answered 2026-12-22: restricted to Copernicus Services; use USGS M2M (`product-download` TASK-010 / TASK-011).
- [ ] Before stage 02 DESIGN: verify CDSE `stac.dataspace.copernicus.eu/v1/` queryables and syntax (`grid:code` `MGRS-` prefix, `statistics.nodata`, CQL2 `filter` vs `query`, L1C vs L2A asset keys). (owner: agent, blocks: 02)

## 11. Decisions & Learnings

- 2026-12-21: Build here rather than on rslearn; the trial runs before stage 04, the part rslearn would duplicate.
- 2026-12-22: Merged `main` into `refactor-stac-architecture` (`7837fb9`), aligning with Python 3.14, `ty`, Makefile 2.4.1, and the `product-download` plan.
- 2026-12-22: Target architecture confirmed (pending `product-download` and stage 03 findings): retire `Asset` / `AssetSubItem` in favor of `pystac.Item` + `odc-stac`; emit COGs (TorchGeo-ready) and chunked CF-annotated Zarrs (PyTorch `DataLoader`-ready) with local sidecar `pystac.Item` JSONs for both downloaded and processed products; keep `geospatial-tools` free of `torch`/`torchgeo` deps; track GeoParquet (`stac-geoparquet` bulk STAC index and vector sample footprints) in Parking Lot.
- 2026-12-22: Stage 01 DESIGN approved: move `download_and_process_sentinel2_asset` into `sentinel_2_best_products.py` alongside `BestProductsForFeatures`, remove old catalog subpackage `__init__.py` re-exports of moved sensor classes, keep `stac/__init__.py` empty (avoid eager heavy imports and duplicate doc pages), and keep existing sensor test filenames during stage 01 (rename in stages 02/05 when multi-catalog tests are added).
- 2026-12-21: Transfer code belongs to the `product-download` plan (confirmed 2026-12-22).
- 2026-12-22: Stage 03 marked `parallel-ok` and `rslearn` scoped to benchmark-only due to `torch` core dependency and lack of a local-file mode (confirmed 2026-12-22).
- 2026-12-22: `StacSearch` (`stac/core.py`) role narrows once `product-download` stage 02 extracts transfer logic and retires `Asset` / `AssetSubItem`: becomes a pure single-catalog STAC search client (no S3 client, no download caches); tracked in Parking Lot so stages 01-02 do not touch download code.
- 2026-12-22: Layered architecture agreed: (1) slim single-catalog `StacSearch` + sensor wrappers, (2) `product-download` transfer -> local `pystac.Item` sidecars, (3) `odc-stac` by-product/by-cube assembly -> COG/Zarr + local `pystac.Item`, (4) config-driven multi-sensor manifest + cube composer parked until after stage 06 proof script. Layers 1-3 stay stateless and use plain serializable inputs (`TargetGrid`, sensor/product/band specs) so layer 4 composes cleanly above them later.
- 2026-12-22: `product-download` stage 01 closed (option A: in-house, pystac-native `download_items` in `geospatial_tools.stac.download`; contract in its RESEARCH.md §7). Landsat L1 moves to USGS M2M; canonical band StrEnums requested for stage 02; pydantic job config parked with the layer 4 composer; shared stage order added in §7. CDSE S1 GRD COGs are GCP-georeferenced only (no CRS): assembly needs a warp before `odc.stac.load()`.
