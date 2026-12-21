# RESEARCH: Product download options

Findings for stage 01 of [PLAN.md](../PLAN.md), following the protocol in [DESIGN.md](DESIGN.md). Evidence is `file:line` on branch `stac-download-research` (commit `44b5cad`), a source URL with version, or a spike command and output.

## 1. Baseline: current download implementation

### 1.1 Download flow

```text
AbstractStacWrapper.download(bands, base_directory)                  core.py:1038
  ├─ search() if no results yet                                       core.py:1052
  └─ StacSearch.download_search_results(bands, base_directory)        core.py:853
       └─ _download_results(results, bands, base_directory)           core.py:825
            ├─ mkdir base_directory
            └─ for item in results (sequential)                       core.py:847
                 └─ _download_assets(item, bands, base_directory)     core.py:761
                      ├─ pick method + auth from self.catalog_name    core.py:776-794
                      └─ for band in bands (sequential)               core.py:796
                           ├─ skip if band not in item.assets         core.py:797
                           ├─ file = <base>/<item.id>_<band><suffix>  core.py:806-807
                           └─ download_stac_asset(url, file, method)  core.py:418
                                ├─ "s3"           → download_url_s3   stac/utils.py:125
                                ├─ "usgs_landsat" → download_url(session=...)   utils.py:180
                                └─ "http"         → download_url(headers=...)   utils.py:180
                      → Asset(asset_id=item.id, sub_items=[AssetSubItem...])
  → list[Asset]; optional Asset.merge_asset / reproject_merged_asset  core.py:285, 328
```

Entry points: the collection wrappers (`Sentinel1Search`, `Sentinel2Search`, `Sentinel3Search` on PC, `Landsat8Search` / `Landsat9Search` on USGS) inherit `AbstractStacWrapper.download`; S1 and S3 lowercase asset keys first (`planetary_computer/sentinel_1.py:155`, `sentinel_3.py:96`). CDSE has no wrapper: it is reached through `StacSearch("copernicus")` directly. `download_and_process_sentinel2_asset` (`planetary_computer/sentinel_2.py:547`) chains search, download, merge and reproject for one PC S2 product.

### 1.2 Per-provider behavior

|             | Planetary Computer                                                                         | Copernicus CDSE                                                                                                                                            | USGS Landsat                                                                                                               |
| ----------- | ------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| Catalog     | `planetarycomputer.microsoft.com/api/stac/v1` (`core.py:38`)                               | `stac.dataspace.copernicus.eu/v1/` (`core.py:39`)                                                                                                          | `landsatlook.usgs.gov/stac-server` (`core.py:40`)                                                                          |
| Auth        | SAS signing of hrefs at search time via `modifier=sign_inplace` (`core.py:65`); no account | OAuth password grant, client `cdse-public` (`copernicus/auth.py:83-90`), plus S3 keys from env (`stac/utils.py:68-69`)                                     | M2M `login-token` (`usgs_landsat/auth.py:78`), `X-Auth-Token` session kept across `usgs.gov` redirects (`auth.py:115-129`) |
| Credentials | none                                                                                       | `COPERNICUS_USERNAME`, `COPERNICUS_PASSWORD`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `COPERNICUS_S3_ENDPOINT`                                       | `USGS_USERNAME`, `USGS_TOKEN`                                                                                              |
| Transfer    | HTTPS `requests` stream, 8 MiB chunks (`utils.py:214, 226`)                                | S3 only: every href, `s3://` or `https://`, is parsed to bucket/key (`stac/utils.py:105-121`) and fetched with `boto3.download_file` (`stac/utils.py:136`) | HTTPS `requests` with session (`core.py:449-451`)                                                                          |
| Granularity | Per asset (STAC asset key = "band")                                                        | Per asset; no whole-product (SAFE / zip) path                                                                                                              | Per asset                                                                                                                  |
| Status      | Works (used by wrappers and notebooks)                                                     | Works where S3 egress exists; not tested from HPC                                                                                                          | Blocked: no M2M credentials; StacSearch warns at init (`core.py:479-480`)                                                  |

### 1.3 Gaps

- **No HTTPS path for CDSE.** The S3 branch handles every CDSE href (`core.py:780-781`, `stac/utils.py:105-121`). If S3 egress is blocked (open question for HPC), CDSE downloads fail.
- **CDSE OAuth token fetched but unused.** `_download_assets` gets a token and builds an `Authorization` header (`core.py:782-784`), but the `s3` branch of `download_stac_asset` never passes headers (`core.py:444-448`). Each CDSE download still needs username and password, and may prompt for them (see M5).
- **Inconsistent error contract.** `download_stac_asset` documents "Path if successful, else None" (`core.py:441-442`). The S3 path does return `None` (`stac/utils.py:138-140`), but the HTTP path re-raises (`utils.py:236`), which aborts the remaining bands and items of the whole `_download_results` loop.
- **Silent partial results.** A requested band missing from an item is logged at INFO and skipped (`core.py:797-799`); the returned `Asset` has fewer sub-items with no flag.
- **No download retries.** Catalog open and search retry (`core.py:62-74`, `core.py:561-583`); asset downloads do not.
- **No resume.** HTTP writes to `<file>.partial` and deletes it on failure (`utils.py:208, 235`); an interrupted large file restarts from zero. No HTTP `Range` support.
- **No concurrency.** Items and bands download sequentially (`core.py:847`, `core.py:796`).
- **No checksum verification.** STAC `file:checksum` / `file:size` are not read; only an HTML content-type check exists on the HTTP path (`utils.py:219-221`).
- **Skip-existing on HTTP only.** `download_url` skips an existing file (`utils.py:204`); `download_url_s3` downloads again every call (`stac/utils.py:125-137`).
- **PC signatures can expire before download.** Hrefs are signed when the search runs (`core.py:65`); there is no re-signing before download, so a long gap between search and download can fail. Token lifetime: unverified, check in TASK-002.
- **No sidecar metadata.** The `pystac.Item` is kept in memory on `AssetSubItem.asset` (`core.py:194`); nothing is written next to the files, so provenance is lost once the Python object is gone.
- **File suffix guess.** When the href path has no suffix, the file is named `.tif` (`core.py:806`), which mislabels non-GeoTIFF assets.
- **USGS downloads blocked.** No M2M credentials; path untested end to end.

### 1.4 Baseline scores

Scale: pass / partial / fail.

| Criterion                               | Score   | Evidence                                                                                                                                                                                                                           |
| --------------------------------------- | ------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| M1 Raw files on disk in provider format | pass    | Assets written byte-for-byte (`utils.py:225-228`, `stac/utils.py:136`); `.tif` fallback suffix caveat (`core.py:806`)                                                                                                              |
| M2 pystac at the boundary               | partial | Search returns `list[pystac.Item]` (`core.py:1017-1036`), but download takes `bands` + `base_directory` on a stateful `StacSearch`; downloading a given `pystac.Item` needs the private `_download_assets` (`core.py:761`)         |
| M3 HTTPS path for every source          | fail    | CDSE is S3-only (`core.py:780-781`, `stac/utils.py:136`)                                                                                                                                                                           |
| M4 Installs with `uv`, no conflicts     | pass    | Project code; deps in `pyproject.toml`                                                                                                                                                                                             |
| M5 Non-interactive auth                 | partial | PC: none needed. CDSE: env vars, but falls back to `input()` / `getpass` with no TTY check (`copernicus/auth.py:43, 51`). USGS: env vars, refuses to prompt when headless (`usgs_landsat/auth.py:37, 48`), credentials unavailable |
| Retries                                 | fail    | None on downloads (see 1.3)                                                                                                                                                                                                        |
| Resume                                  | fail    | `.partial` deleted on failure (`utils.py:235`)                                                                                                                                                                                     |
| Concurrency                             | fail    | Sequential loops (`core.py:796, 847`)                                                                                                                                                                                              |
| Checksum verification                   | fail    | Not implemented                                                                                                                                                                                                                    |
| Idempotent skip of existing files       | partial | HTTP yes (`utils.py:204`); S3 no (`stac/utils.py:136`)                                                                                                                                                                             |
| Local STAC item sidecar                 | fail    | Not written                                                                                                                                                                                                                        |
| Per-asset and whole-product granularity | partial | Per asset only                                                                                                                                                                                                                     |
| Cost of adding a source                 | partial | New branch in `_download_assets` (`core.py:776-794`) and `download_stac_asset` (`core.py:444-454`), plus a catalog factory and wrapper; auth code written per provider                                                             |
| Maintenance                             | partial | Maintained by us only                                                                                                                                                                                                              |
| License                                 | pass    | Project license                                                                                                                                                                                                                    |

### 1.5 Smells

Deferred to the PLAN.md Parking Lot (2026-12-21). None are changed in this stage.

1. **Provider branching inside `StacSearch`.** `_download_assets` switches on `catalog_name` (`core.py:776-794`) and `download_stac_asset` on a `method` string (`core.py:444-454`), with `headers`, `s3_client` and `session` each used by one branch only. Every new provider edits both.
2. **Error contract split** between raising and returning `None` (see 1.3).
3. **Eager S3 client.** `StacSearch("copernicus")` builds a boto3 client at init (`core.py:478-479`), so a search-only session warns about missing S3 keys.
4. **Logger not propagated.** `catalog_generator` ignores its `logger` argument (`core.py:156`); `AbstractStacWrapper` builds `StacSearch(catalog_name)` without its logger (`core.py:968`).
5. **Stale cache in `download_best_cloud_cover_result`.** Returns `downloaded_cloud_cover_sorted_assets[0]` whenever that list exists (`core.py:925-928`), without checking it matches the current best item.
6. **Many mutable result caches on `StacSearch`** (`core.py:469-474`) that callers must invalidate by hand (`core.py:994-1001`).

## 2. Desk review

Checked 2026-12-21. Versions and dates from PyPI; activity from the GitHub API (`pushed_at`). "M4" uses `uv pip compile` of the project plus the candidate (Python 3.12): every candidate resolves with no conflict and no downgrade of numpy, xarray, dask, rasterio or pystac (resolved: numpy 2.5.5, xarray 2026.12.0, dask 2026.11.0, rasterio 1.5.2, pystac 1.16.1). Tool docs were read by a fetch agent; claims it could not confirm are marked "unverified".

### 2.1 Provider inventory per spike row

Verified by querying each catalog (`/collections/<id>` and one item per collection).

| Row | Catalog / collection id                                 | Per-asset format and href                                                                                                                | Whole product                                                  | `file:size` |
| --- | ------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------- | ----------- |
| R1  | PC `sentinel-2-l2a`                                     | COG per band (`profile=cloud-optimized`), HTTPS Azure Blob, SAS-signed                                                                   | Not offered (only `safe-manifest` and `product-metadata` XML)  | no          |
| R2  | PC `sentinel-1-grd`                                     | COG per polarization (`vv`, `vh`), HTTPS Azure Blob                                                                                      | Not offered                                                    | no          |
| R3  | PC `landsat-c2-l2`                                      | COG per band, HTTPS Azure Blob; MTL txt / xml / json                                                                                     | Not offered                                                    | no          |
| R4  | CDSE `sentinel-2-l1c`                                   | JP2 per band; href `s3://eodata/...`, `alternate.https` on `download.dataspace.copernicus.eu`                                            | `Product` asset: zip over HTTPS (OData `$value`), about 100 MB | yes         |
| R5  | CDSE `sentinel-2-l2a`                                   | JP2 per band and resolution, same `s3` + `alternate.https` pattern                                                                       | `Product` zip over HTTPS, about 160 MB                         | yes         |
| R6  | USGS `landsat-c2l1`                                     | GeoTIFF per band, HTTPS `landsatlook.usgs.gov` (login redirect, see memory note); `alternate.s3` on `s3://usgs-landsat` (requester-pays) | Not offered                                                    | no          |
| R7  | PC `sentinel-3-olci-wfr-l2-netcdf` (changed, see below) | NetCDF per variable inside `.SEN3`, HTTPS Azure Blob                                                                                     | Not offered                                                    | yes         |
| R8  | CDSE `sentinel-3-olci-1-efr-ntc`                        | NetCDF per band, `s3` + `alternate.https`                                                                                                | `product` zip over HTTPS, about 140 MB                         | yes         |

Findings:

- **PC has no Sentinel-3 OLCI Level-1.** `sentinel-3-olci-l1b-efr` returns HTTP 404; PC only serves Sentinel-3 Level-2 (`sentinel-3-olci-lfr-l2-netcdf`, `sentinel-3-olci-wfr-l2-netcdf`, SLSTR and SYNERGY L2). R7 moves to `sentinel-3-olci-wfr-l2-netcdf`, which our code already uses. OLCI L1 EFR comes from CDSE only (R8). Our constant `PlanetaryComputerS3Collection.OLCI_L1B = "sentinel-3-olci-l1b-efr"` (`stac/planetary_computer/constants.py:130`) points at a collection that does not exist; tests only check the string (`tests/test_planetary_computer_constants.py:155`).
- **CDSE does have an HTTPS path per asset.** Every `s3://eodata` asset carries an `alternate.https` href (alternate-assets extension v1.2.0), and items declare `auth:schemes` `s3` and `oidc` (authentication extension v1.1.0). Without a token, both the asset alternate and the `Product` zip return HTTP 401 `{"code":"DAT-ZIP-604","message":"Token not found"}`; a CDSE OIDC bearer token is required. The baseline M3 failure (§1.4) is fixable by using `alternate.https` with the token it already fetches.
- **Whole products are offered by CDSE only**, as one zip asset. PC and USGS expose individual files only.
- **CDSE limits** ([Quotas](https://documentation.dataspace.copernicus.eu/Quotas.html)): 4 concurrent download connections per user at 20 MB/s each, 12 TB per rolling 30 days, 2,000 S3 requests per minute, 50,000 direct HTTP COG requests per month; access tokens last 10 minutes, refreshable for 60 minutes.
- **PC SAS tokens**: the token endpoint (`/api/sas/v1/token/sentinel2l2a01/sentinel2-l2`) returned `msft:expiry` 45 minutes after the request time. Full lifetime and re-signing guidance: unverified (the docs page renders with JavaScript).
- **Landsat C2 L1 (R6) alternatives:** PC `landsat-c2-l1` covers Landsat 1-5 MSS only (1972-07-25 to 2013-01-07, verified); not Landsat 8/9. The USGS items point to the AWS requester-pays bucket `s3://usgs-landsat` (verified via `alternate.s3`), reachable through eodag `usgs_satapi_aws` or stac-asset's S3 client with requester-pays, but it needs an AWS account that pays egress, and S3. rslearn docs list a Google Cloud requester-pays Landsat source (`gcp_landsat`, unverified). No free HTTPS source found: R6 stays desk-only.

### 2.2 Download candidates

#### stac-asset 0.4.8 (2026-10-19)

Apache-2.0. Last push 2026-12-08; 49 stars; 18 open issues. Sources: [README](https://github.com/stac-utils/stac-asset), [API](https://stac-asset.readthedocs.io/en/latest/api.html), [CLI](https://stac-asset.readthedocs.io/en/latest/cli.html), [design goals](https://stac-asset.readthedocs.io/en/latest/design-goals.html), [CHANGELOG](https://github.com/stac-utils/stac-asset/blob/main/CHANGELOG.md).

Async library and CLI that downloads the assets of pystac Items, ItemCollections or Collections. Clients: HTTP, S3 (requester-pays), Planetary Computer (signs via the SAS API), Earthdata (PAT), filesystem; picked from the href unless overridden.

| Criterion                     | Score   | Evidence                                                                                                                                                                                                                                                                                                                           |
| ----------------------------- | ------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| M1 Raw files                  | pass    | Downloads assets as-is; include / exclude by asset key                                                                                                                                                                                                                                                                             |
| M2 pystac boundary            | pass    | Takes and returns `pystac.Item` / `ItemCollection` with hrefs rewritten to local paths (API)                                                                                                                                                                                                                                       |
| M3 HTTPS for every source     | partial | PC: built-in client. CDSE: `Config.alternate_assets=["https"]` selects `asset.extra_fields["alternate"]["https"]["href"]` (source `_functions.py:602-621`), with a bearer token via `http_headers` or the OAuth2 middleware. USGS: no client (EROS client removed in 0.2.x); header-only auth across the login redirect unverified |
| M4 Installs, no conflicts     | pass    | Resolves cleanly                                                                                                                                                                                                                                                                                                                   |
| M5 Non-interactive auth       | pass    | PC none; `EARTHDATA_PAT`; `OAUTH2_*` env vars with `password` or `client_credentials` grants (API); fit with CDSE's `cdse-public` client unverified                                                                                                                                                                                |
| Retries                       | pass    | `http_max_attempts` / `s3_max_attempts` default 10                                                                                                                                                                                                                                                                                 |
| Resume                        | fail    | Not documented; range requests listed as not done (design goals)                                                                                                                                                                                                                                                                   |
| Concurrency                   | pass    | asyncio, `max_concurrent_downloads` default 500 (must be lowered to 4 for CDSE)                                                                                                                                                                                                                                                    |
| Checksum                      | fail    | Listed as not done (design goals)                                                                                                                                                                                                                                                                                                  |
| Skip existing                 | pass    | Downloads only if the path is absent or `overwrite=True` (source `_functions.py:46`)                                                                                                                                                                                                                                               |
| Sidecar item                  | pass    | Writes the item JSON with local hrefs when a file name is given; default naming unclear in docs                                                                                                                                                                                                                                    |
| Asset and product granularity | pass    | Per asset; CDSE whole product is the `Product` asset                                                                                                                                                                                                                                                                               |
| Cost of a new source          | pass    | Generic over hrefs; auth via headers / OAuth2 config                                                                                                                                                                                                                                                                               |
| Maintenance                   | partial | Small team, pre-1.0, CLI excluded from semver, several breaking changes in 0.x                                                                                                                                                                                                                                                     |

#### eodag 4.12.1 (2026-12-17)

Apache-2.0. Last push 2026-12-21; 445 stars; 163 open issues. Sources: [docs](https://eodag.readthedocs.io/en/stable/), [providers](https://eodag.readthedocs.io/en/stable/providers.html), [configure](https://eodag.readthedocs.io/en/stable/getting_started_guide/configure.html), [download](https://eodag.readthedocs.io/en/stable/notebooks/api_user_guide/7_download.html), [README](https://github.com/CS-SI/eodag).

Unified search and download over many providers with its own product model (`EOProduct`, `SearchResult`) and product-type catalog. Providers available for our rows (from `dag.available_providers`, run locally with eodag 4.12.1, no credentials set):

- `S2_MSI_L1C`: cop_dataspace, creodias, earth_search, earth_search_gcs, geodes, sara
- `S2_MSI_L2A`: cop_dataspace, creodias, planetary_computer, sara
- `S1_SAR_GRD`: cop_dataspace, creodias, earth_search, geodes, planetary_computer, sara
- `S3_EFR`: cop_dataspace, creodias, eumetsat_ds, sara
- `LANDSAT_C2L1`: planetary_computer (MSS only, see 2.1), usgs_satapi_aws
- `LANDSAT_C2L2`: earth_search, planetary_computer

The `usgs` M2M provider is not listed without credentials (providers needing auth for search are pruned, per configure docs).

| Criterion                     | Score   | Evidence                                                                                                                                                            |
| ----------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| M1 Raw files                  | pass    | Whole product by default (archive extracted unless `extract: false`); per asset via `download(product, asset=<regex>)`                                              |
| M2 pystac boundary            | partial | Own `EOProduct` model; `EOProduct.from_pystac`, `SearchResult.from_pystac` and `as_pystac_object` exist (introspected); round-trip fidelity with our items untested |
| M3 HTTPS for every source     | pass    | cop_dataspace downloads via HTTPS OData; PC anonymous; USGS via M2M provider (unverified, needs `eodag[usgs]`)                                                      |
| M4 Installs, no conflicts     | pass    | Resolves cleanly, also with `[usgs]`                                                                                                                                |
| M5 Non-interactive auth       | pass    | `EODAG__<PROVIDER>__AUTH__CREDENTIALS__<KEY>` env vars or YAML; creodias TOTP is the exception                                                                      |
| Retries                       | partial | Retries ordering of offline products (`wait` / `timeout`); HTTP retry count not documented                                                                          |
| Resume                        | fail    | Not documented                                                                                                                                                      |
| Concurrency                   | pass    | `download_all` with a ThreadPoolExecutor                                                                                                                            |
| Checksum                      | fail    | Not documented                                                                                                                                                      |
| Skip existing                 | pass    | Returns the existing path ("Product already present")                                                                                                               |
| Sidecar item                  | partial | Not documented; `as_pystac_object` would let us write one                                                                                                           |
| Asset and product granularity | pass    | Both                                                                                                                                                                |
| Cost of a new source          | pass    | Many providers built in; new STAC providers via `add_provider`                                                                                                      |
| Maintenance                   | pass    | Active, larger team (CS Group)                                                                                                                                      |

Risk: adopting eodag for search too would replace our pystac-client layer with its product types, which conflicts with "stay a pystac wrapper" (PLAN.md §3). Test it as a downloader fed by `from_pystac`.

#### rslearn 0.1.20 (2026-12-10) and OlmoEarth

rslearn: Apache-2.0, last push 2026-12-11, 103 stars. OlmoEarth repos: "OlmoEarth Artifact License" (not OSI; bars military and extractive uses), `olmoearth-pretrain` 0.1.3. Sources: [rslearn README](https://github.com/allenai/rslearn), [CoreConcepts](https://github.com/allenai/rslearn/blob/master/docs/CoreConcepts.md), [DataSources](https://github.com/allenai/rslearn/blob/master/docs/DataSources.md), [olmoearth_pretrain](https://github.com/allenai/olmoearth_pretrain), [olmoearth_projects](https://github.com/allenai/olmoearth_projects).

ML dataset builder: a JSON-configured dataset of spatiotemporal "windows"; data sources are prepared, ingested (converted into a GeoTIFF tile store) and materialized (cropped, reprojected, mosaicked per window). Broad source coverage: PC (S1, S2 L2A, Landsat C2 L2, S3 SLSTR LST), CDSE via OData (S2 L1C/L2A, S1 GRD, S3 OLCI L1 EFR, SLSTR RBT), USGS M2M, AWS, GCP (incl. requester-pays Landsat C2 L1/L2), Earth Engine. OlmoEarth is Ai2's foundation model family; `olmoearth_projects` uses rslearn to fetch S1/S2. rslearn depends on OlmoEarth (`extra`), not the reverse.

| Criterion                 | Score   | Evidence                                                                                                                  |
| ------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------- |
| M1 Raw files              | fail    | Ingest converts to its tile store; outputs are per-window rasters in its own layout; no raw-download-only mode documented |
| M2 pystac boundary        | fail    | Config-driven sources; no pystac Item input found                                                                         |
| M3 HTTPS for every source | pass    | PC, CDSE OData, USGS M2M sources                                                                                          |
| M4 Installs, no conflicts | partial | Resolves, but `torch` (resolved 2.16.0), lightning and torchvision are core deps, even for download-only use              |
| M5 Non-interactive auth   | pass    | e.g. `COPERNICUS_ACCESS_TOKEN` or `COPERNICUS_USERNAME` / `COPERNICUS_PASSWORD`                                           |

Off the download shortlist (M1, M2). Strong candidate for the Parking Lot ARD / ML-patch product, and a useful catalog of sources and quirks.

#### earthaccess 1.0.0 (2026-11-24)

MIT; last push 2026-12-21; 660 stars. Sources: [README](https://github.com/earthaccess-dev/earthaccess), [docs](https://earthaccess.readthedocs.io/). NASA CMR search, HTTPS (default) or in-region S3 download, `earthaccess.open` streaming, `virtualize()` via VirtualiZarr; auth by `EARTHDATA_USERNAME` / `EARTHDATA_PASSWORD`, `EARTHDATA_TOKEN` or `.netrc`. Returns its own `DataGranule` objects (no pystac). No PC or CDSE; no Landsat C2 L1 found in docs. **Off the shortlist** (M2 fail, M3 out of scope). Relevant later if NASA products (e.g. HLS) are needed.

#### cdsetool 0.3.3 (2026-10-20)

MIT; last push 2026-12-21; 109 stars. Source: [README](https://github.com/CDSETool/CDSETool). CDSE-only query and download of whole products, `filter_pattern` glob to fetch files inside a product (whether it avoids fetching the whole archive: unverified), concurrency option, `.netrc` or username / password. No STAC or pystac. Roadmap still lists HTTP error handling as open. **Off the shortlist** (M2 fail, CDSE only).

### 2.3 Streaming access

Scored per source format. Tools: GDAL `/vsicurl/` via rasterio / rioxarray (project deps), odc-stac 0.5.3 (Apache-2.0, last push 2026-12-14), stackstac 0.5.1 (MIT, last release and push 2024-08-10), VirtualiZarr 2.8.0 (Apache-2.0), kerchunk 0.2.10 (MIT).

| Criterion                  | COG (R1-R3, PC)                                                                                            | JP2 in SAFE (R4, R5, CDSE)                                                                                                                                | NetCDF in SEN3 (R7 PC, R8 CDSE)                                                                               |
| -------------------------- | ---------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| S1 Range reads             | pass: cloud-optimized GeoTIFF                                                                              | partial: GDAL reads JP2 remotely, but stackstac docs warn JPEG2000 is slow without Kakadu                                                                 | partial: HDF5 over HTTP is chatty; VirtualiZarr `HDFParser` can index NetCDF4 / HDF5 (OLCI layout unverified) |
| S2 Where it runs           | Tested locally only; HPC documented (PLAN.md §3)                                                           | same                                                                                                                                                      | same                                                                                                          |
| S3 Auth over long reads    | partial: odc-stac `patch_url=pc.sign` signs at load; SAS expiry (observed 45 min) can hit long lazy graphs | partial: 10-minute CDSE tokens; GDAL needs the bearer header (`GDAL_HTTP_HEADERS`, unverified with CDSE); 50,000 direct HTTP COG requests per month quota | partial: as per catalog                                                                                       |
| S4 Bytes vs full download  | TASK-005                                                                                                   | TASK-005                                                                                                                                                  | desk only                                                                                                     |
| S5 Subset keeps provenance | TASK-005                                                                                                   | TASK-005                                                                                                                                                  | desk only                                                                                                     |

odc-stac: lazy Dask loading, `patch_url`, output `crs` / `resolution`; no auth-header option documented ([load API](https://odc-stac.readthedocs.io/en/latest/_api/odc.stac.load.html)). stackstac: lazy Dask, single-band assets only, `gdal_env` hook, unmaintained since 2024-08 ([repo](https://github.com/gjoseph92/stackstac)). TASK-005 tests GDAL windowed reads and odc-stac. stackstac is desk-only (decided 2026-12-21): same role as odc-stac, weaker fit (single-band, no auth-header option, slow JP2 warning) and no release since 2024-08.

### 2.4 Server-side services

| Criterion                | openEO (CDSE)                                                                                          | Sentinel Hub (CDSE)                                                   | Earth Engine                                                                                                                                                       |
| ------------------------ | ------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Client                   | `openeo` 0.55.1, Apache-2.0                                                                            | `sentinelhub` 3.12.1, MIT                                             | `earthengine-api` 1.7.57, Apache-2.0                                                                                                                               |
| V1 Fidelity              | TASK-006                                                                                               | TASK-006                                                              | TASK-006                                                                                                                                                           |
| V2 Quotas / cost / setup | 10,000 credits per month (temporary boost); 2 concurrent sync and 2 batch jobs; 12 requests per minute | 10,000 processing units and 10,000 requests per month; 300 per minute | Noncommercial Cloud project registration with eligibility check and periodic reverification; free EECU quota then restricted mode; download size limits unverified |
| V3 Non-interactive auth  | OIDC client credentials ("experimental"; clients from the Sentinel Hub dashboard)                      | OAuth client credentials (dashboard, up to 10 clients)                | Service account JSON or Application Default Credentials                                                                                                            |
| V4 Reproducibility       | TASK-006                                                                                               | TASK-006                                                              | TASK-006                                                                                                                                                           |

Sources: [CDSE openEO](https://documentation.dataspace.copernicus.eu/APIs/openEO/openEO.html), [client credentials](https://documentation.dataspace.copernicus.eu/APIs/openEO/authentication/client_credentials.html), [Quotas](https://documentation.dataspace.copernicus.eu/Quotas.html), [EE access](https://developers.google.com/earth-engine/guides/access), [EE service account](https://developers.google.com/earth-engine/guides/service_account).

### 2.5 Credentials checklist

- **TASK-003** (R1, PC): none.
- **TASK-004**:
    - CDSE HTTPS (baseline, stac-asset): `COPERNICUS_USERNAME`, `COPERNICUS_PASSWORD` (token from `cdse-public`); stac-asset may instead use `OAUTH2_GRANT=password`, `OAUTH2_TOKEN_URL`, `OAUTH2_CLIENT_ID=cdse-public`, `OAUTH2_USERNAME`, `OAUTH2_PASSWORD`.
    - CDSE S3: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `COPERNICUS_S3_ENDPOINT` (keys from the CDSE S3 key manager).
    - eodag: `EODAG__COP_DATASPACE__AUTH__CREDENTIALS__USERNAME` / `__PASSWORD`; `EODAG__COP_DATASPACE_S3__AUTH__CREDENTIALS__AWS_ACCESS_KEY_ID` / `__AWS_SECRET_ACCESS_KEY`.
    - R6: blocked (`USGS_USERNAME`, `USGS_TOKEN`, or a paying AWS account for `s3://usgs-landsat`).
- **TASK-005**: CDSE token for R5 (same as TASK-004).
- **TASK-006**: Sentinel Hub OAuth client id and secret; openEO client credentials (or a one-time interactive login); Earth Engine registered Cloud project plus service account key.

### 2.6 Proposed shortlist

Download spikes (TASK-003, TASK-004):

1. **Baseline** (required).
2. **stac-asset**: only candidate passing M1 and M2 outright; generic over hrefs, so CDSE HTTPS and PC work through config. **Tracer-bullet tool** for TASK-003.
3. **eodag**: broadest provider and product coverage, whole-product handling, active maintenance; tests whether a non-pystac library can sit behind a pystac boundary via `from_pystac`.

Approved by the user 2026-12-21.

Off the download shortlist: rslearn (M1, M2; Parking Lot ARD candidate), earthaccess (NASA only, no pystac), cdsetool (CDSE only, no pystac).

## 3. Download spikes

Local machine, run 2026-12-21. One run per cell, so times show the order of magnitude only (network varies). Scripts and how-tos: [spikes/README.md](spikes/README.md).

Columns: tool, version, granularity, transfer, item id, result, wall time (s), size (MB), files, sidecar, as printed by the scripts; rerun and interrupt behavior and commands follow each table.

### 3.1 R1: PC `sentinel-2-l2a`, assets `B04`, `B08`

| tool       | version | granularity | transfer | item id                                                | result | wall time (s) | size (MB) | files    | sidecar                |
| ---------- | ------- | ----------- | -------- | ------------------------------------------------------ | ------ | ------------- | --------- | -------- | ---------------------- |
| baseline   | 0.2.1   | asset       | HTTPS    | S2B_MSIL2A_20240703T154819_R054_T18TWR_20240705T191453 | ok     | 29.5          | 443.0     | 2 x .tif | no                     |
| baseline   | 0.2.1   | asset       | HTTPS    | S2B_MSIL2A_20240703T154819_R054_T18TXR_20240705T191517 | ok     | 27.7          | 422.8     | 2 x .tif | no                     |
| baseline   | 0.2.1   | asset       | HTTPS    | S2A_MSIL2A_20240708T154941_R054_T18TWR_20240708T223939 | ok     | 28.8          | 433.7     | 2 x .tif | no                     |
| stac-asset | 0.4.8   | asset       | HTTPS    | S2B_MSIL2A_20240703T154819_R054_T18TWR_20240705T191453 | ok     | 19.8          | 443.0     | 2 x .tif | yes (`<item id>.json`) |
| stac-asset | 0.4.8   | asset       | HTTPS    | S2B_MSIL2A_20240703T154819_R054_T18TXR_20240705T191517 | ok     | 20.8          | 422.8     | 2 x .tif | yes (`<item id>.json`) |
| stac-asset | 0.4.8   | asset       | HTTPS    | S2A_MSIL2A_20240708T154941_R054_T18TWR_20240708T223939 | ok     | 32.2          | 433.7     | 2 x .tif | yes (`<item id>.json`) |

Whole product: not offered by PC (§2.1).

Commands:

```bash
S=docs/agents/planning/product-download/01-research/spikes
GEO_LOG_LEVEL=WARNING uv run python $S/baseline_download.py --row R1 --out data/spikes/baseline
uv run --with stac-asset python $S/stac_asset_download.py --row R1 --out data/spikes/stac-asset
```

### 3.2 Rerun and interrupt behavior (R1)

Rerun: same command on the full output folder. Interrupt: fresh output folder, `timeout -s INT 12 <command>` (SIGINT after 12 s, during the first item), list the folder, then rerun the plain command.

| Tool       | Rerun                                                                             | After interrupt                                                                         | Rerun after interrupt                                                                             |
| ---------- | --------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| baseline   | Skips existing files: 0.5 to 0.9 s per item (one search request per item remains) | `<file>.partial` (64 MiB of 220 MB); final path untouched                               | Restarts the file from zero, overwrites `.partial`; all items `ok`                                |
| stac-asset | Skips existing files: 0.2 s per item                                              | Truncated files at their **final** paths (82 of 220 MB and 130 of 223 MB); no temp file | **Skips the truncated files and reports success.** Both files open with rasterio but fail on read |

Findings:

- **stac-asset is not safe to interrupt.** It writes straight to the final path, so a killed download leaves a truncated file that the next run treats as done (`overwrite=False` only checks existence). Adopting it would need a temp-file-and-rename wrapper or a size check. PC items carry no `file:size` (§2.1), so the size would have to come from the HTTP `Content-Length`.
- **Our own output check was too weak.** `rasterio.open` reads only the header, so the truncated files first passed as `ok`. `check_output` now also reads the bottom-right pixel (the last full-resolution tile of a COG), which caught both. Every result above was rechecked with the stricter check.
- **Baseline is interrupt-safe but not resumable**: `.partial` plus rename (`utils.py:208, 230`) keeps the final path clean; the restart begins at byte 0 (§1.3).
- **stac-asset downloads an item's assets concurrently**: 20 to 32 s per item against 28 to 30 s for the sequential baseline (one run each).
- **Sidecar** (stac-asset): `<out>/<item id>/<item id>.json`, asset hrefs rewritten to relative local paths, original remote hrefs not kept, and assets not downloaded are dropped from the item. Provenance is partial: the item id and collection link remain.
- **Layout**: baseline writes flat files `<out>/<item id>_<asset key>.tif`; stac-asset writes `<out>/<item id>/<original file name>`.
- **Secrets in logs (baseline)**: the project logs every signed href at INFO on stdout (`core.py:803`), and again at ERROR on failure (`utils.py:234`). PC SAS tokens are read-only and short-lived, but the same pattern would leak any token placed in a URL. The baseline spike strips query strings from those log records. stac-asset printed no hrefs.

## 4. Streaming spikes

Windowed and lazy read results per source format (S1-S5). Filled in TASK-005.

## 5. Server-side spikes

openEO, Sentinel Hub and Earth Engine results (V1-V4). Filled in TASK-006.

## 6. Scoring and recommendation

Comparison per track and the recommended option. Filled in TASK-007.

## 7. Draft stage 02 contract

Inputs, outputs, errors and auth for stage 02. Filled in TASK-008.

## 8. Integration: consumers and adopt vs build

What in the repo uses downloaded products, and per option the changes to adopt a library against the work to build the missing features (I1-I4). Filled in TASK-009, read before §6.
