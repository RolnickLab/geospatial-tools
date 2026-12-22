# Download spikes: how to run them

Throwaway scripts for the stage 01 research ([DESIGN.md](../DESIGN.md), results in [RESEARCH.md](../RESEARCH.md)). They are never imported by `src/`.

## Setup

- Run every command from the repo root, with the project environment (`uv sync` done once).
- Candidate tools are not project dependencies: `uv run --with <package>` adds them for one run.
- Credentials: CDSE rows (R4, R5, R6, R8, R9) need the variables of `.env.example` in `.env`. `uv run --env-file .env` passes them to the scripts. Planetary Computer rows (R1, R2, R3, R7) need none. R6 is Landsat C2 L1 from CDSE: general accounts get HTTP 403 / S3 `AccessDenied` (download reserved for Copernicus Services, RESEARCH.md §3.3); it runs from USGS M2M instead (see [USGS M2M](#usgs-m2m), needs `USGS_USERNAME` / `USGS_TOKEN`).
- Downloads go under `data/spikes/` (gitignored). Delete it when done: `rm -rf data/spikes`. A full run of every script takes tens of GB (Sentinel-1 GRD assets are about 800 MB each).
- Spike rows (catalog, collection, area, dates, assets, whole-product asset) are defined once in `common.py`, in `ROWS`. Every tool downloads the same 3 items per row.
- Each script prints a Markdown table, one row per item, ready to paste into RESEARCH.md §3. Rerun behavior and the command are added by hand.
- `result` is `ok` only if every file passes `check_output` (in `common.py`): rasters must open and their last pixel must be readable, and zips must be valid, which catches truncated rasters and zips. NetCDF files are checked by their header only, so a truncated `.nc` still passes.

Options shared by every script:

- `--row R1` to `R9` (see `ROWS`; R9 is CDSE S1 GRD, run with stac-asset only).
- `--out <dir>` output folder.
- `--granularity asset` (default, the row's band assets) or `product` (whole product zip; CDSE rows only, the others print "not offered").
- `--transfer https` (default) or `s3`: stac-asset and eodag only, CDSE rows only. The baseline always uses S3 for CDSE.

## Baseline (project code)

Downloads each item with the project's `StacSearch.download_search_results`.

```bash
GEO_LOG_LEVEL=WARNING uv run --env-file .env python docs/agents/planning/product-download/01-research/spikes/baseline_download.py --row R1 --out data/spikes/baseline
```

- Expected output: 3 table rows with `ok`, 2 `.tif` files per item, about 430 MB per item for R1.
- Files land flat in `--out`, named `<item id>_<asset key>.<suffix>`.
- `GEO_LOG_LEVEL=WARNING` hides the project's INFO logs, which go to stdout and would mix with the table. The script strips URL query strings (SAS signatures) from those logs either way.

## stac-asset

Downloads each item with `stac_asset.blocking.download_item`, keeping only the requested assets.

```bash
uv run --with stac-asset --env-file .env python docs/agents/planning/product-download/01-research/spikes/stac_asset_download.py --row R5 --transfer https --out data/spikes/stac-asset
```

- PC rows: signing is built in. CDSE over HTTPS: uses each asset's `alternate.https` href and stac-asset's OAuth2 password grant with the `cdse-public` client and `COPERNICUS_USERNAME` / `COPERNICUS_PASSWORD`. CDSE over S3: `COPERNICUS_S3_ENDPOINT` plus `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`, with `s3_requester_pays=True` because stac-asset only signs S3 requests in that mode.
- CDSE whole products over S3 print "not offered": the product asset has only an HTTPS href.
- Expected output: 3 table rows with `ok` and `sidecar` `yes (<item id>.json)`.
- Files land in `--out/<item id>/` with their original file names, next to the item JSON whose asset hrefs point to the local files.
- "Unclosed client session" warnings from aiohttp on CDSE rows are stac-asset's, not the script's.

## eodag

Downloads each item with eodag.

```bash
uv run --with eodag --env-file .env python docs/agents/planning/product-download/01-research/spikes/eodag_download.py --row R5 --granularity product --out data/spikes/eodag
```

- PC rows: the pystac item is converted with `EOProduct.from_pystac`. CDSE rows: eodag does not recognize CDSE STAC items, so the script finds each item again by id with eodag's own search (`cop_dataspace` for HTTPS, `cop_dataspace_s3` for S3). R6 has no eodag collection on those providers, so it goes through `from_pystac` too (eodag's generic STAC provider). The `result` column says which path was used.
- Credentials: the script copies the project's variables to the names eodag reads (`EODAG__COP_DATASPACE__AUTH__CREDENTIALS__USERNAME`, and so on), unless those are already set.
- eodag renames asset keys, so the script maps each row's keys to eodag's (`EODAG_ASSET_PATTERNS`).
- Expected output: 3 table rows; files land in `--out/<item id>/<product title>/`, plus a `.downloaded` record eodag uses to skip finished products.
- CDSE over HTTPS (`cop_dataspace`) has no per-asset entries: `--granularity asset` downloads the whole product, and the result says so.
- `--provider usgs` (R6 only, add `--with 'eodag[usgs]'`): finds each item by id on eodag's `usgs` provider (`LANDSAT_C2L1`) and downloads the product bundle, extracted. `USGS_TOKEN` goes in eodag's password field: the `usgs` package sends it to M2M `login-token`. eodag stores the M2M API key in `~/.usgs`.

## USGS M2M

Downloads R6 (Landsat C2 L1) from USGS through the M2M API: per band (`B4`, `B5`) or as product bundles (`.tar`, about 1.2-1.3 GB). Needs an ERS account with M2M download access and an application token (root README, "USGS Landsat (M2M API)").

```bash
uv run --env-file .env python docs/agents/planning/product-download/01-research/spikes/usgs_m2m_download.py --row R6 --granularity asset --out data/spikes/r6-usgs
```

- Items come from the R6 CDSE search: Landsat display ids are the same in both catalogs.
- Flow: `scene-list-add`, `download-options`, `download-request` per file, then a plain GET on the signed URL it returns. HTTPS only.
- Expected output: 3 table rows with `ok`; asset runs take about 11 s per item (2 `.tif`, about 190 MB), product runs about 75 s per item. A rerun skips files already on disk.
- Files land in `--out/<item id>/`. No sidecar is written; each bundle contains the item's USGS STAC JSON (`_stac.json`, remote hrefs).

## Streaming: GDAL windowed reads

Reads only the `STREAM_AOI` window of the row's two band assets from the remote files, without downloading them. R1 (PC COG) and R5 (CDSE JP2).

```bash
GEO_LOG_LEVEL=WARNING uv run --env-file .env python docs/agents/planning/product-download/01-research/spikes/streaming_windowed.py --row R5 --transfer https --out data/spikes/streaming --write-cog
```

- CDSE over HTTPS passes the token in `GDAL_HTTP_HEADERS` on the `alternate.https` href; over S3 it reads `s3://` hrefs through `COPERNICUS_S3_ENDPOINT` and the AWS keys.
- Expected output: 3 table rows with `ok: 2 x 396 x 340 px`, the MB received (approximate, whole machine) and the full size of both band files.
- `--write-cog` writes `<item id>_subset.tif` (2-band COG) and `<item id>_subset.json` (STAC item with a `derived_from` link to the source item) in `--out`.

## Streaming: odc-stac

Loads the same window lazily with `odc.stac.load()`, then computes it, and reports which `proj:*`, `nodata` and `data_type` fields each item lacks.

```bash
GEO_LOG_LEVEL=WARNING uv run --with odc-stac --env-file .env python docs/agents/planning/product-download/01-research/spikes/streaming_lazy.py --row R1
```

- PC hrefs are signed with `patch_url`; CDSE uses the same GDAL settings as the windowed script, through `odc.stac.configure_rio`.
- Expected output: 3 table rows with `ok: 2 bands, ...`. R1 prints `float32, nodata None` and lists `nodata, data_type` as missing; R5 prints `uint16, nodata 0` and no gaps.
- Writes nothing to disk.

## Server-side: Sentinel Hub, openEO, Earth Engine

Ask each service for the 3 items of R5 (S2 L2A `B04`, `B08`) or R6 (Landsat C2 L1 `B4`, `B5`) over `STREAM_AOI`, on the exact grid of the raw reference, then compare pixel by pixel.

```bash
S=docs/agents/planning/product-download/01-research/spikes
GEO_LOG_LEVEL=WARNING uv run --env-file .env python $S/server_sentinelhub.py --row R5
GEO_LOG_LEVEL=WARNING uv run --with openeo --env-file .env python $S/server_openeo.py --row R5
GEO_LOG_LEVEL=WARNING uv run --with earthengine-api --env-file .env python $S/server_earthengine.py --row R6 --project <cloud project>
```

- Prerequisites: the raw references from earlier spikes, `data/spikes/streaming-https/<item id>_subset.tif` (R5, `streaming_windowed.py --transfer https --write-cog --out data/spikes/streaming-https`) and `data/spikes/r6-usgs/<item id>/` with band files and bundle (R6, `usgs_m2m_download.py` with `--granularity asset` and `product`).
- Sentinel Hub and openEO (CDSE): default `--auth password` uses `COPERNICUS_USERNAME` / `COPERNICUS_PASSWORD` (`cdse-public` token). `--auth client` uses an OAuth client created on the [CDSE dashboard](https://shapps.dataspace.copernicus.eu/dashboard/) (User settings, OAuth clients), in `SCI_HUB_CLIENT_ID` / `SCI_HUB_CLIENT_SECRET`. The secret is shown only once, at creation: if lost, create a new client.
- Earth Engine: a Cloud project registered for Earth Engine (`--project` or `EE_PROJECT`) and Application Default Credentials (`gcloud auth application-default login`, or a service account key in `GOOGLE_APPLICATION_CREDENTIALS`).
- openEO prints "not offered" for R6 (no Landsat Level-1 collection on CDSE). Sentinel Hub returns Landsat as TOA reflectance; the script converts the USGS DN with the bundle's MTL to compare.
- Expected output: 3 table rows with `ok`, the output grid, the per-band difference with the raw pixels, and "first run", then "same pixels" on a rerun. Each request is a few hundred pixels: about 0.3 Sentinel Hub processing units.
- Files land in `--out/<row>/<item id>.tif`.

## Full matrix

`run_matrix.sh <log file>` runs every cell twice, then the interrupt tests. It needs tens of GB and a few hours; logs of the 2026-12-21 run are in `results/`.

## Try it yourself

- Another row or granularity: change `--row` or `--granularity`.
- Rerun the same command: most cells skip existing files, but the baseline over S3 and eodag per-asset over S3 download again (RESEARCH.md §3.3).
- Interrupt a download (Ctrl+C after a few seconds), list the output folder, then rerun. See RESEARCH.md §3 for what each tool leaves behind.
