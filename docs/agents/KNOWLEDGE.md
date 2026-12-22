# Project Knowledge Base

## STAC Catalogs

- **Planetary Computer (PC):** Primary data source. Uses `planetary-computer` library for `sign_inplace` modifier.
    - No Sentinel-3 OLCI Level-1: `sentinel-3-olci-l1b-efr` returns HTTP 404; PC serves Sentinel-3 Level-2 only.
        `PlanetaryComputerS3Collection.OLCI_L1B` names that missing collection (open bug, parked in
        `docs/agents/planning/product-download/PLAN.md`). OLCI L1 EFR is on CDSE (`sentinel-3-olci-1-efr-ntc`).
    - `landsat-c2-l1` covers Landsat 1-5 MSS only (1972 to 2013), not Landsat 8/9.
    - No whole-product asset: items expose individual files (COG, NetCDF, XML) only. No `file:size`.
    - SAS tokens returned by the token endpoint expired 45 minutes after the request (observed 2026-12-21). Hrefs
        are signed at search time, so a long gap before download can fail.
    - `sentinel-2-l2a` assets carry no `nodata` or `data_type` (no raster extension): `odc.stac.load()` returns float32
        with no nodata unless `dtype` / `nodata` are passed (2026-12-22). CDSE S2 assets carry both.
- **Copernicus Data Space Ecosystem (CDSE):** Added in Feb 2026.
    - STAC API used by the code: `https://stac.dataspace.copernicus.eu/v1/` (`COPERNICUS_API` in `stac/core.py`).
        `https://catalogue.dataspace.copernicus.eu/stac` is a separate endpoint ("asset-level STAC catalogue",
        STAC 1.0.0); do not mix the two (checked 2026-12-21).
    - Auth: OIDC Bearer token required for asset downloads.
    - Asset hrefs are `s3://eodata/...`; each has an `alternate.https` href on `download.dataspace.copernicus.eu`
        (alternate-assets extension). Without a bearer token it returns HTTP 401
        `{"code":"DAT-ZIP-604","message":"Token not found"}`; with one it supports range requests (HTTP 206).
    - Whole products are one asset, `Product` (Sentinel-2) or `product` (Sentinel-3 OLCI): an HTTPS OData zip with
        `file:size` and `file:checksum`, and no S3 alternate.
    - GDAL range reads work on the `alternate.https` hrefs with `GDAL_HTTP_HEADERS="Authorization: Bearer <token>"`, and on
        `s3://` hrefs with `AWS_S3_ENDPOINT` (host only) and `AWS_VIRTUAL_HOSTING=FALSE` (2026-12-22).
    - Paging through search results can return HTTP 429 `{"error":"WAF","message":"Rate limit exceeded"}`. Ask for
        all needed items in one page (`limit`).
    - Quotas: 4 concurrent download connections per user; access tokens last 10 minutes (CDSE Quotas page).
    - Landsat C2 L1 (`landsat-c2-l1-oli-tirs`, Landsat 8 from 2015, 9 from 2021) is searchable, but download is reserved for
        Copernicus Services and Collaborative Ground Segments: general accounts get HTTP 403 `DAT-ZIP-608` "Access forbidden"
        over HTTPS and `AccessDenied` over S3 (reproduced 2026-12-22). openEO and Sentinel Hub can process it for all users.
    - Collection IDs: `sentinel-2-l2a`, `sentinel-1-slc`, etc.
    - `sentinel-1-grd` items are COGs (ids end in `_COG`) georeferenced by GCPs only: no geotransform, `proj:code` null.
        They need a GCP warp before grid assembly (checked 2026-12-22). Some scenes over Quebec are HH/HV, not VV/VH.
    - Sentinel Hub and openEO accept a `cdse-public` password-grant token as well as dashboard OAuth clients; openEO needs
        `authenticate_oidc_access_token(..., provider_id="CDSE")` for it (checked 2026-12-22).
    - S2 L2A from Sentinel Hub, openEO and Earth Engine (`S2_SR_HARMONIZED`) is harmonized by default: values are 1000
        lower than the JP2 (baseline 04.00+). Sentinel Hub gives raw values with `processing.harmonizeValues: false`.
    - Sentinel Hub `landsat-ot-l1` serves bands in REFLECTANCE units only (sun-corrected TOA), no DN; CDSE openEO lists
        no Landsat Level-1 collection. Both CDSE services mosaic same-day tiles or scenes: a request picks a day, not a
        product.
    - Dashboard OAuth client secrets are shown only once, at creation; a lost secret means creating a new client
        (`unauthorized_client` on the token endpoint otherwise).
    - Implementation: `src/geospatial_tools/stac/copernicus/auth.py` and `src/geospatial_tools/stac/copernicus/constants.py`
- **USGS Landsat (`landsatlook.usgs.gov/stac-server`):** search is anonymous; downloads need the M2M API (checked 2026-12-22).
    - M2M `login-token` takes `USGS_USERNAME` plus an ERS application token (`USGS_TOKEN`). An account with only the `user`
        permission (M2M `permissions`) can search but gets HTTP 403 HTML on `download-options`: M2M download access must be
        requested on the ERS profile ("Request Access", reviewed in 24 to 48 business hours). Once granted,
        `permissions` returns `user`, `download`, `order`.
    - STAC asset hrefs ignore the M2M `X-Auth-Token` header and redirect to the ERS login page (HTTP 200, HTML), so
        `build_usgs_session()` in `stac/usgs_landsat/auth.py` cannot download them; downloads go through M2M
        `download-options` / `download-request`.
    - Download flow (verified 2026-12-22 on `landsat_ot_c2_l1`): `scene-list-add` (`idField: displayId`) →
        `download-options` (`includeSecondaryFileGroups: true`) lists the product bundle (about 1.2 GB) and per-band files
        under `secondaryDownloads` (e.g. `..._B4.TIF`, 88 MB) → `download-request` returns `availableDownloads[].url` on
        `landsatlook.usgs.gov`. That URL is signed: a plain GET with no header works and honors `Range` (HTTP 206). Keep
        its query string out of logs.
    - M2M quirks: `download-request` labels are capped at 50 characters (`INPUT_INVALID`); `download-options`
        `filesize` under-reports bundles by 160-220 KB, so check `Content-Length` instead. Each bundle `.tar` holds the
        scene's USGS STAC item (`<display id>_stac.json`, remote hrefs, projection v1.0.0, no raster extension).
    - eodag's `usgs` provider takes the application token as its password (the `usgs` package calls `login-token`).

## Known Issues & Fixes

- **stac.py Bug (Fixed):** `CATALOG_NAME_LIST` was incorrectly initialized from a string (`frozenset("abc")` -> `{'a', 'b', 'c'}`). Fixed to use a list (`frozenset(["abc"])`).

### Open: `StacSearch` (`stac/core.py`), found 2026-12-16

Reproduced offline with a fake catalog and real `pystac.Item` objects (pystac-client 0.9.0, pystac 1.14.3):

- **Stale ranking after a new search.** `search()` and `search_for_date_ranges()` overwrite `search_results` only. `cloud_cover_sorted_results` and `filtered_results` keep the previous search's items, and `_generate_best_results()` prefers `filtered_results`, so the `download_*` methods can download items from the old search. `AbstractStacWrapper._invalidate_state()` clears only `search_results` and `downloaded_search_assets`. Workaround: one `StacSearch` per search.
- **Duplicates after a retry in `search_for_date_ranges()`.** `results` is created before the retry loop, and each retry restarts from the first date range without clearing it. An `APIError` on the second of two ranges gives `[A, B, A, B, C, D]`.
- **Null cloud cover crashes the sort.** `sort_results_by_cloud_coverage()` uses `.get("eo:cloud_cover", float("inf"))`, which covers a missing key but not `"eo:cloud_cover": null`: `TypeError: '<' not supported between instances of 'NoneType' and 'int'`.
- **`download_best_cloud_cover_result()` ignores its arguments after a sorted download.** If `downloaded_cloud_cover_sorted_assets` is set, it returns that list's first element without checking `bands` or `base_directory`.
- **An empty filter result falls back to the unfiltered list.** `_generate_best_results()` tests `if self.filtered_results:`, which treats `[]` like "never filtered". When every item fails `filter_no_data()`, the `download_*` methods download items that failed the filter, with no warning. `sentinel_2_complete_tile_search()` guards against this by checking the filtered list itself.
- **One failed HTTP band download aborts the whole batch.** `geospatial_tools.utils.download_url()` re-raises on failure, so the exception escapes `_download_results()`: items already downloaded are not returned and the result slot stays `None`.
- **Missing nodata property passes `filter_no_data()`.** The default is `0`, so items without the property are kept silently. Check the property name for each collection.
- **Band names can shift on merge.** `Asset.bands` holds the requested bands, not the downloaded ones, and `raster.merge_raster_bands` names bands by position. A band missing from an item mislabels every later band in the merged file.

Reproduced with live downloads (product-download research):

- **Signed hrefs in logs.** `_download_assets()` logs every asset href at INFO on stdout (`Downloading {band} from {asset_url}`), including PC SAS query strings; `download_url()` logs it again at ERROR on failure. Reproduced 2026-12-21 (product-download research, TASK-003).
- **Existing S3 files are downloaded again.** `download_url_s3()` has no skip-if-exists check, unlike `download_url()`; a rerun re-fetches every CDSE file. Reproduced 2026-12-21 (TASK-004).
- **Failed S3 downloads are silent.** `stac.utils.download_url_s3()` catches every exception and returns `None`, so a missing Copernicus band leaves only a log line, the opposite of the HTTP contract above. Reproduced 2026-12-21 (TASK-004): a CDSE whole-product download returns an `Asset` with no files.

From code reading only, not reproduced:

- **`first_x_num_of_items=0` downloads everything** in `download_sorted_by_cloud_cover_search_results()`, because `0` is falsy.
- **Copernicus token fetched per item and unused.** `_download_assets()` requests a token for every item, but the `"s3"` branch of `download_stac_asset()` never passes `headers`; S3 downloads authenticate with the AWS keys from the environment.

## Makefile

The project uses a makefile. Use 'make targets' to discover the targets.

## QA

- Use 'make precommit', 'make check-lint', 'make mypy' and 'make test' to validate code.

## Sentinel-1 (SAR)

- **`sar:polarizations` needs `eq` with the exact array on Planetary Computer.** The PC STAC API does not support
    `contains` on array properties (it returns an Internal Server Error). `eq` matches only items whose list is exactly the one given:
    `{"sar:polarizations": {"eq": ["VV", "VH"]}}`. See `Sentinel1Search` in `stac/planetary_computer/sentinel_1.py`.
- **Asset keys and property values use different cases; never substitute one for the other.**
    `PlanetaryComputerS1Band.VV == "vv"` (lowercase) is the asset key in `item.assets["vv"]`.
    `PlanetaryComputerS1Polarization.VV == "VV"` (uppercase) is the STAC property value used in queries.
    The wrong one silently returns empty results or causes missing-asset errors.
- **`abc.ABC` alone does not prevent direct instantiation; an `@abstractmethod` is required.** `AbstractStacWrapper`
    (`stac/core.py`) declares `_build_collection_query()` abstract so that instantiating it raises `TypeError`. An ABC
    subclass with no abstract method is fully instantiable.
- **PC GRD items can be HH/HV.** Over Montreal in July 2024, the first `sentinel-1-grd` items are `1SDH` (assets `hh`, `hv`). Filter with `sar:polarizations` `eq` `["VV", "VH"]` when VV/VH is needed.
- **Planetary Computer S1 collections.** Standard GRD is `sentinel-1-grd` (`PlanetaryComputerS1Collection.GRD`).
    RTC (Radiometric Terrain Corrected) is the separate `sentinel-1-rtc` collection, not covered by the current S1
    client. SLC is not available on Planetary Computer.
