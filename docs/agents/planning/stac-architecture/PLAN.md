# PLAN: Sensor-first STAC architecture

## 1. Problem & Why

Users must know which catalog hosts a sensor and how that catalog names bands and filters. There is also no shared way to mosaic scenes onto one grid, which snowgalileo and later projects need.

## 2. Success Criteria

- [ ] Sentinel-2 and Landsat 8/9: product, dates and area are enough; `catalog_name` is optional.
- [ ] The same band names (`RED`, `NIR`) work on every supported catalog.
- [ ] Raw files stay on disk; mosaic and reprojection are a separate step.
- [ ] Snowgalileo's Sentinel-2 bands, rebuilt from STAC, match its existing cubes within a tolerance set in stage 06.

## 3. Constraints

- **The product-download plan owns how files are transferred** (`docs/agents/planning/product-download/`, worktree `new_download_tools`): tool choice, auth, file layout, sidecar items, error behavior. This plan owns sensor classes, catalog defaults, band and filter names, grid and mosaic.
- Old import paths may break; `CHANGES.md` gets one line.
- Default catalog: Planetary Computer for Level-2, Copernicus for Level-1.
- An unsupported product/catalog pair raises an error; never switch catalog silently.
- About 400 counted lines per PR.

## 4. Non-goals

- Any change to download code, before or after the download decision.
- Custom or local STAC catalogs. A catalog of our own outputs is already drafted in `add-project-persistance/`.
- Snowgalileo's 308-band layout, cube filenames and model code.
- Radiometric preprocessing in the library, Sentinel-1 terrain correction, temporal composites.

## 5. Stages

- **01 Sensor layout (active).** First merge `main` into this branch: it is well behind (Python 3.14, `ty`, STAC fixes). Then move `sentinel_1.py`, `sentinel_2.py`, `sentinel_3.py` and `landsat.py` up to `stac/`; split the best-product workflow into `sentinel_2_best_products.py`; update tests, scripts and notebooks. Done when tests pass with no behavior change.
- **02 Sentinel-2 search on two catalogs.** Add `catalog_name`, common band names and L1C. Fix the Copernicus filters: `s2:mgrs_tile` and `s2:nodata_pixel_percentage` return nothing there; use `grid:code` and `statistics.nodata`. Done when the same L2A query returns scenes and resolves `RED` to the right asset on both catalogs.
- **03 Grid tool trial (time-boxed, no library code).** One snowgalileo cell, one date, Sentinel-2 L1C, compared with the existing cube: rslearn, odc-stac on the downloaded files, and snowgalileo's own mosaic code. Done when a short `RESEARCH.md` records match, glue code needed and a choice for stage 04.
- **04 Grid, mosaic, reproject.** Add `TargetGrid` (CRS, resolution, bounds) and mosaic with the tool chosen in 03. If that is our own code, port `_scene_ops.py` and `reproject_to_cell` from snowgalileo. Done when scenes from two UTM zones land on one grid.
- **05 Landsat 8/9.** Level-2 from Planetary Computer, Level-1 from Copernicus. Done when both levels download and mosaic onto a `TargetGrid`.
- **06 Snowgalileo proof.** Rebuild its Sentinel-2 bands for one cell and window; apply the -1000 offset in the proof script.

## 6. Stage Contracts

- **01 → 02:** stable path `geospatial_tools.stac.sentinel_2.Sentinel2Search`; `core.py` keeps its name because tests patch it.
- **01 → product-download stage 02:** 01 merges first, so the download work starts from the new file paths.
- **02 → product-download stage 02:** search returns `pystac.Item` objects plus resolved asset keys. That holds whether they keep our code, wrap stac-asset or wrap eodag.
- **product-download → 04, 05:** local raster paths only. Mosaic takes plain paths, never `Asset`, whose layout and naming may change.
- **03 → 04:** if an external tool wins, stage 04 is re-planned with you before any work starts.
- **04 → 05, 06:** every output matches its `TargetGrid` exactly in CRS, transform and shape. Resampling is chosen per call; snowgalileo parity needs nearest.

## 7. What waits for the download decision

- Stages 01 to 04 do not wait. Stage 03 can use files fetched by the download spikes or by hand.
- Stage 05 waits for product-download stage 02: Copernicus Level-1 needs its working HTTPS path.
- Stage 06 waits for the same, for Sentinel-2 L1C.
- Its streaming results (TASK-005) decide whether stage 04 later reads only the bbox from remote files.

## 8. To pass to the download research

- **Landsat 8/9 Level-1 is on Copernicus:** `landsat-c2-l1-oli-tirs` returned late-2025 scenes over Alberta and Switzerland. RESEARCH.md row R6 says no free HTTPS source was found; a download still has to be tested.
- rslearn is off its download shortlist but parked for analysis-ready data. The stage 03 trial covers that part, so it should not be repeated there.

## 9. Parking Lot

- User-supplied catalogs and `file://` assets, once this repo publishes its own products.
- Sentinel-1 catalog override; catalog code cleanup in `core.py`, after the download decision.
- Open `StacSearch` bugs in `KNOWLEDGE.md`: separate PRs.

## 10. Open Questions

- [ ] Which cell, date and tolerance for stages 03 and 06? (you, blocks 03)
- [ ] Is adding odc-stac to the rslearn trial fine? It takes pystac items and sets output CRS and resolution, so it may fit better. (you, blocks 03)

## 11. Decisions

- 2026-12-21: build here rather than on rslearn; the trial runs before stage 04, the part rslearn would duplicate.
- 2026-12-21: transfer code belongs to the product-download plan (to confirm).
- 2026-12-21: stage order and the trial's position (to confirm).
