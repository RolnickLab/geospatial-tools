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
- **USGS downloads blocked.** STAC asset hrefs redirect to the ERS login page even with the M2M `X-Auth-Token`; only the M2M download flow works (TASK-011, §3.3).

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
- **Landsat C2 L1 (R6) alternatives:** PC `landsat-c2-l1` covers Landsat 1-5 MSS only (1972-07-25 to 2013-01-07, verified); not Landsat 8/9. The USGS items point to the AWS requester-pays bucket `s3://usgs-landsat` (verified via `alternate.s3`), reachable through eodag `usgs_satapi_aws` or stac-asset's S3 client with requester-pays, but it needs an AWS account that pays egress, and S3. rslearn docs list a Google Cloud requester-pays Landsat source (`gcp_landsat`, unverified). Cross-plan note (`stac-architecture`, 2026-12-21): CDSE collection `landsat-c2-l1-oli-tirs` returned late-2025 Landsat 8/9 Level-1 scenes over Alberta and Switzerland, but download is restricted to Copernicus Services: general accounts get HTTP 403 / S3 `AccessDenied`, and all users can process it through openEO and Sentinel Hub (TASK-010, §3.3).

### 2.2 Download candidates

#### stac-asset 0.4.8 (2026-10-19)

Apache-2.0. Last push 2026-12-08; 49 stars; 18 open issues. Sources: [README](https://github.com/stac-utils/stac-asset), [API](https://stac-asset.readthedocs.io/en/latest/api.html), [CLI](https://stac-asset.readthedocs.io/en/latest/cli.html), [design goals](https://stac-asset.readthedocs.io/en/latest/design-goals.html), [CHANGELOG](https://github.com/stac-utils/stac-asset/blob/main/CHANGELOG.md).

Async library and CLI that downloads the assets of pystac Items, ItemCollections or Collections. Clients: HTTP, S3 (requester-pays), Planetary Computer (signs via the SAS API), Earthdata (PAT), filesystem; picked from the href unless overridden.

| Criterion                     | Score   | Evidence                                                                                                                                                                                                                                                                                                                           |
| ----------------------------- | ------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| M1 Raw files                  | pass    | Downloads assets as-is; include / exclude by asset key                                                                                                                                                                                                                                                                             |
| M2 pystac boundary            | pass    | Takes and returns `pystac.Item` / `ItemCollection` with hrefs rewritten to local paths (API)                                                                                                                                                                                                                                       |
| M3 HTTPS for every source     | partial | PC: built-in client. CDSE: `Config.alternate_assets=["https"]` selects `asset.extra_fields["alternate"]["https"]["href"]` (source `_functions.py:602-621`), with a bearer token via `http_headers` or the OAuth2 middleware. USGS: no client (EROS client removed in 0.2.x); STAC hrefs redirect to ERS login: M2M headers ignored |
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

The `usgs` M2M provider is not listed without credentials (providers needing auth for search are pruned, per configure docs). With credentials, `LANDSAT_C2L1` maps to M2M `landsat_ot_c2_l1`; downloads are whole bundles only (TASK-011, §3.3).

| Criterion                     | Score   | Evidence                                                                                                                                                            |
| ----------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| M1 Raw files                  | pass    | Whole product by default (archive extracted unless `extract: false`); per asset via `download(product, asset=<regex>)`                                              |
| M2 pystac boundary            | partial | Own `EOProduct` model; `EOProduct.from_pystac`, `SearchResult.from_pystac` and `as_pystac_object` exist (introspected); round-trip fidelity with our items untested |
| M3 HTTPS for every source     | pass    | cop_dataspace downloads via HTTPS OData; PC anonymous; USGS via M2M provider (`eodag[usgs]`, bundles only, verified on R6 in TASK-011)                              |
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

| Criterion                  | COG (R1-R3, PC)                                                                                            | JP2 in SAFE (R4, R5, CDSE)                                                                                                                                            | NetCDF in SEN3 (R7 PC, R8 CDSE)                                                                               |
| -------------------------- | ---------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| S1 Range reads             | pass: cloud-optimized GeoTIFF                                                                              | partial: GDAL reads JP2 remotely, but stackstac docs warn JPEG2000 is slow without Kakadu                                                                             | partial: HDF5 over HTTP is chatty; VirtualiZarr `HDFParser` can index NetCDF4 / HDF5 (OLCI layout unverified) |
| S2 Where it runs           | Tested locally only; HPC documented (PLAN.md §3)                                                           | same                                                                                                                                                                  | same                                                                                                          |
| S3 Auth over long reads    | partial: odc-stac `patch_url=pc.sign` signs at load; SAS expiry (observed 45 min) can hit long lazy graphs | partial: 10-minute CDSE tokens; GDAL needs the bearer header (`GDAL_HTTP_HEADERS`, works with CDSE alternates, §4.1); 50,000 direct HTTP COG requests per month quota | partial: as per catalog                                                                                       |
| S4 Bytes vs full download  | TASK-005                                                                                                   | TASK-005                                                                                                                                                              | desk only                                                                                                     |
| S5 Subset keeps provenance | TASK-005                                                                                                   | TASK-005                                                                                                                                                              | desk only                                                                                                     |

odc-stac: lazy Dask loading, `patch_url`, output `crs` / `resolution`; no auth-header option documented ([load API](https://odc-stac.readthedocs.io/en/latest/_api/odc.stac.load.html)). stackstac: lazy Dask, single-band assets only, `gdal_env` hook, unmaintained since 2024-08 ([repo](https://github.com/gjoseph92/stackstac)). TASK-005 tests GDAL windowed reads and odc-stac. stackstac is desk-only (decided 2026-12-21): same role as odc-stac, weaker fit (single-band, no auth-header option, slow JP2 warning) and no release since 2024-08.

### 2.4 Server-side services

| Criterion                | openEO (CDSE)                                                                                          | Sentinel Hub (CDSE)                                                   | Earth Engine                                                                                                                                                       |
| ------------------------ | ------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Client                   | `openeo` 0.55.1, Apache-2.0                                                                            | `sentinelhub` 3.12.1, MIT                                             | `earthengine-api` 1.7.57, Apache-2.0                                                                                                                               |
| V1 Fidelity              | §5                                                                                                     | §5                                                                    | §5                                                                                                                                                                 |
| V2 Quotas / cost / setup | 10,000 credits per month (temporary boost); 2 concurrent sync and 2 batch jobs; 12 requests per minute | 10,000 processing units and 10,000 requests per month; 300 per minute | Noncommercial Cloud project registration with eligibility check and periodic reverification; free EECU quota then restricted mode; download size limits unverified |
| V3 Non-interactive auth  | OIDC client credentials ("experimental"; clients from the Sentinel Hub dashboard)                      | OAuth client credentials (dashboard, up to 10 clients)                | Service account JSON or Application Default Credentials                                                                                                            |
| V4 Reproducibility       | §5                                                                                                     | §5                                                                    | §5                                                                                                                                                                 |

Sources: [CDSE openEO](https://documentation.dataspace.copernicus.eu/APIs/openEO/openEO.html), [client credentials](https://documentation.dataspace.copernicus.eu/APIs/openEO/authentication/client_credentials.html), [Quotas](https://documentation.dataspace.copernicus.eu/Quotas.html), [EE access](https://developers.google.com/earth-engine/guides/access), [EE service account](https://developers.google.com/earth-engine/guides/service_account).

### 2.5 Credentials checklist

- **TASK-003** (R1, PC): none.
- **TASK-004**:
    - CDSE HTTPS (baseline, stac-asset): `COPERNICUS_USERNAME`, `COPERNICUS_PASSWORD` (token from `cdse-public`); stac-asset may instead use `OAUTH2_GRANT=password`, `OAUTH2_TOKEN_URL`, `OAUTH2_CLIENT_ID=cdse-public`, `OAUTH2_USERNAME`, `OAUTH2_PASSWORD`.
    - CDSE S3: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `COPERNICUS_S3_ENDPOINT` (keys from the CDSE S3 key manager).
    - eodag: `EODAG__COP_DATASPACE__AUTH__CREDENTIALS__USERNAME` / `__PASSWORD`; `EODAG__COP_DATASPACE_S3__AUTH__CREDENTIALS__AWS_ACCESS_KEY_ID` / `__AWS_SECRET_ACCESS_KEY`.
    - R6 USGS M2M: `USGS_USERNAME`, `USGS_TOKEN` (application token; the account needs M2M download access, root README). eodag `usgs`: `EODAG__USGS__API__CREDENTIALS__USERNAME` / `__PASSWORD` (the token).
- **TASK-005**: CDSE token for R5 (same as TASK-004).
- **TASK-006**: `COPERNICUS_USERNAME` / `COPERNICUS_PASSWORD` (password-grant token, works for Sentinel Hub and openEO), or an OAuth client from the Sentinel Hub dashboard (`SCI_HUB_CLIENT_ID` / `SCI_HUB_CLIENT_SECRET`); Earth Engine: a registered Cloud project (`EE_PROJECT` or `--project`) and Application Default Credentials.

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

### 3.3 All rows (TASK-004)

Local machine, 2026-12-21, 3 items per row, every cell run twice (the second run is the rerun). One line per cell; per-item rows are in [`spikes/results/2026-12-21-matrix.txt`](spikes/results/2026-12-21-matrix.txt) and [`spikes/results/2026-12-21-fixes.txt`](spikes/results/2026-12-21-fixes.txt). [`spikes/run_matrix.sh`](spikes/run_matrix.sh) reproduces every cell with the final scripts.

Three harness fixes were made after the first pass, and the affected cells were rerun or rechecked:

- The output check flagged normal files inside products (HTML index pages, PNG banners, auxiliary data) and zips saved without a suffix. It now recognizes zips by their signature and checks data files only. Products already on disk were rechecked without downloading again.
- eodag uses its own asset keys and stac-asset needs requester-pays mode to sign S3 requests (both in §3.5). The scripts now handle both, and those cells were rerun.

stac-asset whole product over S3 was rerun on R4 only after the script started reporting it "not offered": R5 and R8 take the same code path, and their first-pass log rows show HTTP 401.

Times are per item, first run. "Skips" means the rerun found the files and did not download them.

| Row                | Tool       | Granularity | Transfer | Result                                                       | Time (s) | MB per item | Rerun                                                     |
| ------------------ | ---------- | ----------- | -------- | ------------------------------------------------------------ | -------- | ----------- | --------------------------------------------------------- |
| R1 PC S2 L2A       | baseline   | asset       | HTTPS    | 3/3 ok                                                       | 27-30    | 433         | skips (0-1 s)                                             |
| R1                 | stac-asset | asset       | HTTPS    | 3/3 ok                                                       | 17-25    | 433         | skips (0 s)                                               |
| R1                 | eodag      | asset       | HTTPS    | 3/3 ok                                                       | 18-21    | 433         | skips (2 s)                                               |
| R2 PC S1 GRD       | baseline   | asset       | HTTPS    | 3/3 ok                                                       | 71-82    | 1287        | skips (1-2 s)                                             |
| R2                 | stac-asset | asset       | HTTPS    | 3/3 ok                                                       | 55-67    | 1287        | skips (1 s)                                               |
| R2                 | eodag      | asset       | HTTPS    | 3/3 ok                                                       | 53-62    | 1287        | skips (2 s)                                               |
| R3 PC Landsat L2   | baseline   | asset       | HTTPS    | 3/3 ok                                                       | 14-15    | 189         | skips (0-1 s)                                             |
| R3                 | stac-asset | asset       | HTTPS    | 3/3 ok                                                       | 8-14     | 189         | skips (0 s)                                               |
| R3                 | eodag      | asset       | HTTPS    | 3/3 ok                                                       | 9-11     | 189         | skips (2 s)                                               |
| R7 PC S3 WFR L2    | baseline   | asset       | HTTPS    | 3/3 ok                                                       | 4-5      | 13          | skips (0-1 s)                                             |
| R7                 | stac-asset | asset       | HTTPS    | 3/3 ok                                                       | 2        | 13          | skips (0 s)                                               |
| R7                 | eodag      | asset       | HTTPS    | 3/3 ok                                                       | 3        | 13          | skips (1-2 s)                                             |
| R1, R2, R3, R7     | all        | product     | -        | not offered by PC                                            | -        | -           | -                                                         |
| R4 CDSE S2 L1C     | baseline   | asset       | S3       | 3/3 ok                                                       | 7-13     | 221         | **downloads again** (7-13 s)                              |
| R4                 | baseline   | product     | S3       | **0/3, silent**: "0 of 1 assets downloaded", only a log line | 1-6      | 0           | same                                                      |
| R4                 | stac-asset | asset       | HTTPS    | 3/3 ok                                                       | 11-21    | 221         | skips (0 s)                                               |
| R4                 | stac-asset | asset       | S3       | 3/3 ok (requester-pays workaround)                           | 14-15    | 221         | skips (0 s)                                               |
| R4                 | stac-asset | product     | HTTPS    | 2/3 ok, 1 timeout at 300 s                                   | 99-188   | 753         | skips; the timed-out item downloaded (38 s)               |
| R4                 | stac-asset | product     | S3       | not offered (product asset has no S3 href)                   | -        | -           | -                                                         |
| R4                 | eodag      | asset       | HTTPS    | **whole product downloaded**: no assets to filter            | 99-148   | 753         | skips (2-3 s)                                             |
| R4                 | eodag      | asset       | S3       | 3/3 ok                                                       | 10-11    | 221         | **downloads again** into a second layout (442 MB on disk) |
| R4                 | eodag      | product     | HTTPS    | 3/3 ok                                                       | 64-212   | 753         | skips (2-4 s)                                             |
| R4                 | eodag      | product     | S3       | 3/3 ok                                                       | 31-38    | 753         | skips (3-4 s)                                             |
| R5 CDSE S2 L2A     | baseline   | asset       | S3       | 3/3 ok                                                       | 7-14     | 232         | **downloads again** (7-14 s)                              |
| R5                 | baseline   | product     | S3       | **0/3, silent**                                              | 1-6      | 0           | same                                                      |
| R5                 | stac-asset | asset       | HTTPS    | 3/3 ok                                                       | 16-35    | 232         | skips (0 s)                                               |
| R5                 | stac-asset | asset       | S3       | 3/3 ok (requester-pays workaround)                           | 15-16    | 232         | skips (0 s)                                               |
| R5                 | stac-asset | product     | HTTPS    | 3/3 ok                                                       | 70-164   | 999         | skips (0 s)                                               |
| R5                 | stac-asset | product     | S3       | not offered (inferred from R4)                               | -        | -           | -                                                         |
| R5                 | eodag      | asset       | HTTPS    | **whole product downloaded**                                 | 73-252   | 999         | skips (2-4 s)                                             |
| R5                 | eodag      | asset       | S3       | 3/3 ok                                                       | 10-12    | 232         | **downloads again** into a second layout                  |
| R5                 | eodag      | product     | HTTPS    | 3/3 ok                                                       | 76-114   | 999         | skips (3-5 s)                                             |
| R5                 | eodag      | product     | S3       | 3/3 ok                                                       | 41-43    | 999         | skips (4 s)                                               |
| R8 CDSE S3 EFR L1  | baseline   | asset       | S3       | 3/3 ok                                                       | 2-4      | 56          | **downloads again** (3-4 s)                               |
| R8                 | baseline   | product     | S3       | **0/3, silent**                                              | 1        | 0           | same                                                      |
| R8                 | stac-asset | asset       | HTTPS    | 3/3 ok                                                       | 4-20     | 56          | skips (0 s)                                               |
| R8                 | stac-asset | asset       | S3       | 3/3 ok (requester-pays workaround)                           | 4-5      | 56          | skips (0 s)                                               |
| R8                 | stac-asset | product     | HTTPS    | 2/3 ok, 1 timeout at 300 s                                   | 71-168   | 880         | skips; the timed-out item timed out again                 |
| R8                 | stac-asset | product     | S3       | not offered (inferred from R4)                               | -        | -           | -                                                         |
| R8                 | eodag      | asset       | HTTPS    | **whole product downloaded**                                 | 83-158   | 894         | skips (1-2 s)                                             |
| R8                 | eodag      | asset       | S3       | 3/3 ok                                                       | 5        | 56          | **downloads again** into a second layout                  |
| R8                 | eodag      | product     | HTTPS    | 3/3 ok                                                       | 85-155   | 894         | skips (1-3 s)                                             |
| R8                 | eodag      | product     | S3       | 3/3 ok                                                       | 29-32    | 894         | skips (1-2 s)                                             |
| R6 CDSE Landsat L1 | baseline   | asset       | S3       | **0/3, silent**: "0 of 2 assets downloaded"                  | 1-2      | 0           | same                                                      |
| R6                 | baseline   | product     | S3       | **0/3, silent**                                              | 1-6      | 0           | same                                                      |
| R6                 | stac-asset | asset       | HTTPS    | **0/3**: HTTP 403 `DAT-ZIP-608` "Access forbidden"           | \<5      | 0           | same                                                      |
| R6                 | stac-asset | asset       | S3       | **0/3**: S3 `AccessDenied` on GetObject                      | \<5      | 0           | same                                                      |
| R6                 | stac-asset | product     | HTTPS    | **0/3**: HTTP 403 `DAT-ZIP-608`                              | 1-2      | 0           | same                                                      |
| R6                 | stac-asset | product     | S3       | not offered (product asset has no S3 href)                   | -        | -           | -                                                         |
| R6                 | eodag      | all         | both     | not supported: no CDSE Landsat collection in eodag           | 0        | 0           | same                                                      |
| R6 USGS M2M        | m2m script | asset       | HTTPS    | 3/3 ok                                                       | 11-12    | 192-198     | skips (2 s)                                               |
| R6                 | m2m script | product     | HTTPS    | 3/3 ok (bundle `.tar`)                                       | 30-33    | 1222-1314   | skips (2-4 s)                                             |
| R6                 | eodag usgs | product     | HTTPS    | 3/3 ok (bundle, extracted)                                   | 54-59    | 1222-1314   | **downloads again** (54-59 s)                             |
| R6                 | eodag usgs | asset       | HTTPS    | not offered (bundle only)                                    | -        | -           | -                                                         |
| R6                 | baseline   | all         | HTTPS    | fails (paper): STAC hrefs redirect to ERS login              | -        | -           | -                                                         |
| R6                 | stac-asset | all         | HTTPS    | not supported (paper): no M2M step                           | -        | -           | -                                                         |
| R9 CDSE S1 GRD     | stac-asset | asset       | HTTPS    | 3/3 ok (COG, GCPs, no CRS)                                   | 203-275  | 1224-1388   | skips (0 s)                                               |
| R9                 | stac-asset | asset       | S3       | 3/3 ok                                                       | 79-90    | 1224-1388   | skips (0 s)                                               |
| R9                 | stac-asset | product     | HTTPS    | 3/3 ok                                                       | 111-214  | 1231-1396   | skips (0 s)                                               |
| R9                 | stac-asset | product     | S3       | not offered (product asset has no S3 href)                   | -        | -           | -                                                         |

Throughput, from one run per cell (MB per item over time per item): PC over HTTPS about 15-25 MB/s for large files; CDSE over S3 about 20-30 MB/s; CDSE over HTTPS (OData and asset alternates) about 5-15 MB/s, with large swings. Whole products are 3 to 16 times the size of the two bands the rows ask for (S2 L1C about 750 MB, S2 L2A about 1 GB, S3 OLCI EFR about 0.9 GB).

R6 (TASK-010, 2026-12-22): CDSE `landsat-c2-l1-oli-tirs` has the same Landsat 8 scenes as R3 (paths 014/015, rows 028/029, July 2024), but CDSE restricts their download. The token is valid (the same request on an S2 asset answers 206) and the product is online (OData `Online: true`); Landsat answers `DAT-ZIP-608` "Access forbidden" over HTTPS and `AccessDenied` over S3. CDSE: "Remote download is restricted to Copernicus Services and Collaborative Ground Segments on request"; "Access to the Landsat data is available to all users via the CDSE streamlined access services openEO and SentinelHub APIs" ([CDSE news, 2026-07-07](https://dataspace.copernicus.eu/news/2026-7-7-landsat-8-collection-2-level-1-now-available-full-coverage-2015-copernicus-data-space), [Landsat-8 docs](https://documentation.dataspace.copernicus.eu/Data/ComplementaryData/Landsat8.html)). eodag has no Landsat collection on `cop_dataspace` / `cop_dataspace_s3`; its `from_pystac` fallback builds a generic provider that fails before any request (`MisconfiguredError: Incompatible auth plugin`). Raw log: [`spikes/results/2026-12-22-r6.txt`](spikes/results/2026-12-22-r6.txt).

R6 from USGS M2M (TASK-011, 2026-12-22): same 3 scenes, dataset `landsat_ot_c2_l1`, account with M2M download access and an application token. `download-request` returns signed `landsatlook.usgs.gov` URLs that need no header and honor `Range`. Per-band files are the bundle's GeoTIFFs (88-104 MB each). Bundles are plain `.tar` (24 files: 11 bands, QA, angle bands, MTL, thumbnails and the scene's USGS STAC JSON). The first product run flagged size mismatches: `download-options` `filesize` under-reports bundles by 160-220 KB, while the tars were complete; the script now checks `Content-Length` and the product cells were rerun. eodag's `usgs` provider (`LANDSAT_C2L1`) takes the application token as its password, downloads the bundle as `<id>.tar.gz` (a plain tar), extracts it to `<id>.tar/` and keeps the archive (twice the disk); its `.downloaded` record does not match on rerun, so it downloads again. Baseline and stac-asset are on paper: both fetch STAC hrefs, which redirect to the ERS login page (KNOWLEDGE.md). Raw log: [`spikes/results/2026-12-22-r6-usgs.txt`](spikes/results/2026-12-22-r6-usgs.txt).

R9 (TASK-008 quick check, 2026-12-22): CDSE `sentinel-1-grd`, 3 IW GRDH VV/VH items, stac-asset only (the source was the question; the tools behave as on R4 / R5 / R8). CDSE serves S1 GRD as COGs (item ids end in `_COG`), about 0.6-0.7 GB per polarization, plus a `Product` zip (1.2-1.4 GB) over HTTPS only; some scenes over the AOI are HH/HV only. The COGs carry 210 GCPs (EPSG:4326) and no geotransform: `proj:code` is null and the assets have no `proj:transform`, so they are in radar geometry and need a GCP warp before any grid assembly. Assets declare `nodata: 0` and `data_type: uint16`. Throughput: HTTPS about 5-6 MB/s, S3 about 15 MB/s. Raw log: [`spikes/results/2026-12-22-r9.txt`](spikes/results/2026-12-22-r9.txt).

### 3.4 Interrupt behavior on CDSE (R5)

Fresh output folder, SIGINT after 15 s, list the folder, rerun. Interrupt tests were limited to R5 (the PC case is §3.2); every tool, transfer and granularity that can be interrupted was covered.

| Tool, cell                | Left on disk after SIGINT                                        | Rerun                                                |
| ------------------------- | ---------------------------------------------------------------- | ---------------------------------------------------- |
| baseline, asset S3        | Both files complete: the download finished within 15 s           | Downloads again (13.7 s)                             |
| stac-asset, asset HTTPS   | **Truncated files at final paths** (69 of 108 MB, 113 of 130 MB) | **Skips them and reports success**; files unreadable |
| stac-asset, asset S3      | **Truncated files at final paths** (96 of 108 MB, 97 of 130 MB)  | **Skips them and reports success**; files unreadable |
| stac-asset, product HTTPS | **Truncated `$value`** (17 of 1060 MB)                           | **Skips it and reports success**; invalid zip        |
| eodag, asset S3           | Both files complete (nested layout)                              | Downloads again into a second layout (4 files)       |
| eodag, product HTTPS      | Partial `<product>.zip` (7 MB)                                   | Downloads the product again, extracts it: ok (247 s) |
| eodag, product S3         | Nothing                                                          | Downloads the product: ok (43 s)                     |

### 3.5 Findings (TASK-004)

stac-asset 0.4.8:

- **Not safe to interrupt, on any transfer.** Truncated files stay at their final paths and are skipped on rerun (§3.2, §3.4). Any adoption needs a temp-file-and-rename wrapper or a size check; CDSE items carry `file:size` (and `file:checksum` on products), PC items do not.
- **S3 requests are anonymous unless requester-pays is on.** `S3Client._create_client` uses `signature_version=UNSIGNED` when `requester_pays` is false (`s3_client.py:142-145`), so CDSE answers `InvalidAccessKeyId`. Setting `s3_requester_pays=True` signs with the environment's AWS keys and works against CDSE, which ignores the extra `RequestPayer` parameter.
- **CDSE HTTPS works through config only**: `alternate_assets=["https"]` plus the built-in OAuth2 password grant with the `cdse-public` client. No project auth code needed.
- **Default total timeout of 300 s per request** (`http_client_timeout`) killed 2 of 9 whole-product downloads; it must be raised for large files on slow links.
- **Whole products are saved as `$value`**, the last segment of the OData URL, with no extension.
- **No whole products over S3**: the CDSE product asset has only an HTTPS href.
- aiohttp logs "Unclosed client session" after each CDSE item (sessions not closed by the blocking API).
- Writes the item JSON sidecar in every run (§3.2 for its limits).

eodag 4.12.1:

- **`EOProduct.from_pystac` recognizes PC items only.** CDSE STAC items fall back to a generic provider with AWS auth, so the spike finds each CDSE item again with eodag's own search by id (`cop_dataspace`, `cop_dataspace_s3`). Behind a pystac API, that means a second search per CDSE item and a mapping from STAC collection ids to eodag collection ids.
- **Asset keys are renamed** on import: PC `vv` becomes `VV`, Landsat and Sentinel-3 keys become file names (`..._SR_B4.TIF`, `chl_nn.nc`), CDSE `B04_10m` becomes `B04`. A wrapper needs a key map per collection.
- **The asset filter is silently ignored when the product has no assets.** `cop_dataspace` (HTTPS) products have none, so asking for 2 bands downloads the whole product (750 MB to 1 GB instead of about 230 MB).
- **Per-asset downloads are not idempotent.** Reruns over S3 download the files again into a second layout (a copy of the remote path), doubling disk use. Separate per-asset calls also mix layouts (seen while setting up the spike: the first file lands at the product root, later ones under a copy of the remote path), so the spike asks for all assets in one call with a regex. Whole-product reruns are skipped through its `.downloaded` record.
- **Interrupt-safe for whole products**: a partial zip is replaced on the next run (§3.4).
- Extracts products by default (SAFE / SEN3 folders); no sidecar item.

Baseline (project code):

- **CDSE reruns download everything again** over S3 (no skip-if-exists in `download_url_s3`).
- **Whole products fail silently**: the S3 path cannot fetch the HTTPS OData href; the result is an `Asset` with no files and one log line.
- CDSE over S3 is 2 to 3 times faster than CDSE over HTTPS in these runs, so S3 is worth keeping where egress allows (HPC still untested, PLAN.md Parking Lot).

CDSE Landsat C2 L1 (R6, TASK-010):

- **No download for general accounts**, on any tool or transfer: Landsat L1 is in the CDSE catalog but its download is reserved for Copernicus Services. openEO and Sentinel Hub were the only open CDSE routes (server-side, §5); the raw-file source is USGS M2M (TASK-011, below).
- The baseline fails silently again (S3 path returns no files and no error).

USGS Landsat C2 L1 (R6, TASK-011):

- **USGS M2M is the raw-file Landsat 8/9 L1 source**: per band (about 17 MB/s here) and as bundles (about 40 MB/s), with a free ERS account once M2M download access is granted. HTTPS only, no S3.
- No tool on the shortlist covers it well: eodag fetches bundles only, re-downloads on rerun and doubles disk use; stac-asset and the baseline cannot pass the login redirect. Per-band M2M download is a small in-house client (about 150 lines in the spike).
- Each bundle carries a USGS STAC item, but with remote hrefs, projection v1.0.0 and no raster extension: a stage 02 sidecar would rewrite hrefs and add `nodata` / `data_type`.

## 4. Streaming spikes

Local machine, 2026-12-22. Two bands per row (R1 `B04`, `B08`; R5 `B04_10m`, `B08_10m`), the same 3 items as §3, over `STREAM_AOI` (about 4 x 3 km, moved inside the T18TWR / T18TXR overlap so every item covers it). Every read returned 2 x 396 x 340 pixels at 10 m. "MB received" is the machine-wide network counter delta (`psutil`), so it is approximate. GDAL windowed times include two 1-byte range requests per item for the full file size. Scripts and how-tos: [spikes/README.md](spikes/README.md).

### 4.1 Results

| Row         | Tool          | Transfer | Time per item (s) | MB received per item | Full bands (MB) | Full download (§3.3, s) |
| ----------- | ------------- | -------- | ----------------- | -------------------- | --------------- | ----------------------- |
| R1 PC COG   | GDAL windowed | HTTPS    | 1.7-3.5           | 1.6-3.2 (0.4-0.8%)   | 423-443         | 17-30                   |
| R1          | odc-stac      | HTTPS    | 0.4-2.3           | 1.7-3.2              | 423-443         | 17-30                   |
| R5 CDSE JP2 | GDAL windowed | HTTPS    | 31-33             | 4.5-6.3 (2-3%)       | 227-238         | 16-35 (stac-asset)      |
| R5          | GDAL windowed | S3       | 27-52             | 4.2-5.3 (2%)         | 227-238         | 7-16                    |
| R5          | odc-stac      | HTTPS    | 14-17             | 4.3-6.3              | 227-238         | 16-35 (stac-asset)      |
| R5          | odc-stac      | S3       | 9-14              | 4.1-4.5              | 227-238         | 7-16                    |

GDAL windowed reads the bands one after the other; odc-stac reads them in parallel (Dask), which explains most of its lead on R5. CDSE HTTPS range reads work with the bearer token in `GDAL_HTTP_HEADERS` on the `alternate.https` href; CDSE S3 works through `/vsis3/` with `AWS_S3_ENDPOINT` and `AWS_VIRTUAL_HOSTING=FALSE`.

### 4.2 Scores per format

| Criterion                  | COG (R1, PC)                                                                                                                             | JP2 in SAFE (R5, CDSE)                                                                                                                          | NetCDF in SEN3 (R7 PC, R8 CDSE), desk only                                                                                              |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| S1 Range reads             | pass: under 1% of the bytes, seconds per item                                                                                            | partial: works over HTTPS and S3 and saves bytes (2-3%), but takes as long as or longer than downloading both bands                             | partial: HDF5 over HTTP is chatty; files are small (R7 about 6 MB, R8 about 28 MB per variable, §3.3), so downloading them costs little |
| S2 Where it runs           | Local only. HPC: Fir and Mila compute jobs can stream; other DRAC compute nodes cannot (no internet)                                     | same                                                                                                                                            | same                                                                                                                                    |
| S3 Auth over long reads    | partial (not tested): SAS tokens expire (observed 45 min); hrefs are signed when the read or `load()` is set up, so a late compute fails | partial (not tested): the bearer header is a fixed GDAL setting and tokens last 10 minutes; odc-stac has no refresh hook. S3 keys do not expire | as per catalog                                                                                                                          |
| S4 Bytes vs full download  | pass: 0.4-0.8% of the bytes, about 10 times faster or more                                                                               | bytes pass, time fail: 2-3% of the bytes; odc-stac about as fast as a full S3 download, plain GDAL 2 to 7 times slower                          | not measured: small files                                                                                                               |
| S5 Subset keeps provenance | pass: COG plus sidecar item with a `derived_from` link to the source item and `proj:*`, `nodata`, `data_type`; odc-stac reloads it       | pass: same                                                                                                                                      | not measured                                                                                                                            |

### 4.3 Metadata `odc.stac.load()` needs (cross-plan input for `stac-architecture` stages 03 and 04)

- **CDSE S2 L2A (R5): complete.** STAC 1.1 with raster v2: each asset has `proj:code`, `proj:shape`, `proj:transform`, `nodata: 0`, `data_type: uint16` (plus `raster:scale` 0.0001 and `raster:offset` -0.1). odc-stac loads uint16 with nodata 0.
- **PC S2 L2A (R1): no `nodata` or `data_type`.** `proj:shape` and `proj:transform` are on the assets and `proj:code` on the item, but the raster extension is not used. odc-stac falls back to float32 with no nodata: twice the memory, and the 0 fill value is not masked unless the caller passes `dtype` and `nodata`.
- **CDSE Landsat C2 L1 (R6 item, TASK-010):** `proj:*`, `raster:scale` and `raster:offset` per asset; no `nodata` or `data_type`.
- **CDSE S1 GRD (R9 item, TASK-008):** `nodata: 0`, `data_type: uint16`, `proj:shape`, but `proj:code` null and no `proj:transform`: the COGs are georeferenced by GCPs only, so `odc.stac.load()` cannot place them without a warp (PC S1 GRD is also GCP-based).
- **Sidecar items** (frozen stage 02 contract): odc-stac ignored `proj:*` until the item declared the projection and raster extensions in `stac_extensions` ("Failed to auto-guess CRS/resolution."). A multi-band asset loads as `<key>.1`, `<key>.2`, so keeping the original band keys means one asset per band.

### 4.4 Findings

- **Streaming pays off on COGs**: the PC rows can be read by window or lazily at a fraction of the bytes and time, so a subset product does not need the raw download first.
- **Not on JP2 in SAFE**: CDSE S2 range reads save bytes but not time. For CDSE, downloading the bands (S3 where egress allows) stays the better path; streaming only helps when bandwidth, not time, is the limit.
- **NetCDF rows**: files are small; download them (desk).
- Stage 02 sidecars must declare their extensions and keep one asset per band key; PC items need `nodata` / `data_type` added or passed explicitly before `odc.stac.load()`.

## 5. Server-side spikes

Local machine, 2026-12-22. Each service was asked for the 3 items of R5 (S2 L2A `B04`, `B08`) and R6 (Landsat 8 C2 L1 `B4`, `B5`) over `STREAM_AOI`, on the exact grid of the raw reference (CRS, transform, size), so outputs compare pixel by pixel. Raw references: TASK-005 subsets for R5, TASK-011 USGS band files for R6. Every cell ran twice. Raw log: [`spikes/results/2026-12-22-server.txt`](spikes/results/2026-12-22-server.txt).

### 5.1 Results

| Service      | Row | Result      | Time per item (s) | Quota per item | Output                         | vs raw                                                                     | Rerun       |
| ------------ | --- | ----------- | ----------------- | -------------- | ------------------------------ | -------------------------------------------------------------------------- | ----------- |
| Sentinel Hub | R5  | 3/3 ok      | 1.4-2.0           | 0.342 PU       | uint16, raw grid               | identical on 2/3; the T18TXR item gets the T18TWR pixels (same-day mosaic) | same pixels |
| Sentinel Hub | R6  | 3/3 ok      | 1.1-1.5           | 0.076 PU       | float32 TOA reflectance        | equal to USGS DN converted with MTL on 2/3; 014028 gets 014029 (mosaic)    | same pixels |
| openEO       | R5  | 3/3 ok      | 7-18              | not reported   | int16, nodata -32768, raw grid | raw minus 1000 (harmonized); T18TXR as above                               | same pixels |
| openEO       | R6  | not offered | -                 | -              | -                              | no Landsat Level-1 collection (only `LANDSAT_BIMONTHLY_MOSAIC`)            | -           |
| Earth Engine | R5  | 3/3 ok      | 13-15             | not reported   | uint16, nodata 0, raw grid     | raw minus 1000 on 3/3 (`S2_SR_HARMONIZED`)                                 | same pixels |
| Earth Engine | R6  | 3/3 ok      | 1.0-1.4           | not reported   | uint16 DN, nodata 0, raw grid  | identical on 3/3                                                           | same pixels |

### 5.2 Scores

| Criterion                | openEO (CDSE)                                                             | Sentinel Hub (CDSE)                                                                               | Earth Engine                                                                                   |
| ------------------------ | ------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| V1 Fidelity              | partial: exact grid, S2 values harmonized (offset removed); no Landsat L1 | pass for S2 with `harmonizeValues: false` (bit-identical); Landsat as TOA reflectance only, no DN | pass: exact grid, Landsat DN identical; S2 harmonized only (non-harmonized `S2_SR` deprecated) |
| Item selection           | by day: same-day tiles are mosaicked                                      | by day: same-day tiles and scenes are mosaicked                                                   | by product id (`PRODUCT_ID`, `LANDSAT_PRODUCT_ID`)                                             |
| V2 Quotas / cost / setup | credits per month (§2.4), no cost header on sync requests                 | 0.342 PU per 396 x 340 x 2 S2 request: the 10,000 requests per month bind before the PU quota     | Cloud project registered for noncommercial use; no per-request cost reported                   |
| V3 Non-interactive auth  | pass: client credentials, or a `cdse-public` password-grant token         | pass: client credentials, or a `cdse-public` password-grant token                                 | pass: Application Default Credentials (gcloud); service account untested                       |
| V4 Reproducibility       | pass: same pixels on rerun                                                | pass: same pixels on rerun                                                                        | pass: same pixels on rerun                                                                     |

### 5.3 Findings

- **Server-side subsets can equal the raw files.** Sentinel Hub (S2, raw values) and Earth Engine (Landsat DN) return bit-identical pixels on the raw grid, in 1-2 s per item. They are a path B source (subset by time, bbox and bands) where the format does not stream well (CDSE JP2, §4) or downloads are closed (CDSE Landsat L1).
- **Defaults are not raw.** openEO and Earth Engine S2 L2A remove the processing-baseline offset (values 1000 lower than the JP2 from baseline 04.00); Sentinel Hub does too unless `harmonizeValues: false`. Sentinel Hub serves Landsat L1 as TOA reflectance only. A raw-file contract must pin these options or record them in the sidecar.
- **The CDSE services pick a day, not a product.** Overlapping same-day tiles (S2 T18TWR / T18TXR) and scenes (Landsat rows 028 / 029) are mosaicked, so one requested item comes back with its neighbor's pixels. Earth Engine filters by product id.
- **openEO on CDSE has no Landsat L1**, despite the CDSE note that Landsat is available through openEO and Sentinel Hub (§3.3).
- Each service has its own request model (evalscript, process graph, `computePixels` with an Earth Engine image); none returns a STAC item, so a sidecar would be built from the source item plus the request.

## 6. Scoring and recommendation

Desk scores (§1.4, §2) updated with spike evidence (§3-§5). Options as in §8: **A** build in-house (extend the baseline), **B** wrap stac-asset, **C** wrap eodag.

### 6.1 Download track

| Criterion             | A: baseline                                    | B: stac-asset 0.4.8                                     | C: eodag 4.12.1                                                |
| --------------------- | ---------------------------------------------- | ------------------------------------------------------- | -------------------------------------------------------------- |
| M1 Raw files          | pass (§1.4)                                    | pass (§3.3)                                             | partial: extracts products, renames keys (§3.5)                |
| M2 pystac boundary    | partial: stateful `StacSearch` (§1.4)          | pass: items in, items out (§2.2)                        | partial: `EOProduct`; `from_pystac` recognizes PC only (§3.5)  |
| M3 HTTPS every source | fail: CDSE S3 only, USGS hrefs blocked (§1.4)  | partial: PC, CDSE by config; no USGS (§3.5)             | partial: PC, CDSE OData, USGS bundles only (§3.3)              |
| M5 Headless auth      | partial: CDSE prompts with no TTY check (§1.4) | pass (§2.2)                                             | pass (§2.2, TASK-011)                                          |
| Interrupt safety      | pass: `.partial` then rename (§3.2)            | **fail**: truncated files kept and skipped (§3.2, §3.4) | partial: products safe; per-asset S3 downloads again (§3.4)    |
| Skip existing         | partial: HTTP yes, S3 no (§3.3)                | pass, existence only (§3.2)                             | partial: products yes; per-asset S3 and USGS no (§3.3)         |
| Retries, timeouts     | fail (§1.4)                                    | pass, but 300 s default killed 2/9 products (§3.5)      | partial (§2.2)                                                 |
| Concurrency           | fail (§1.4)                                    | pass (§3.2)                                             | pass (§2.2)                                                    |
| Resume, checksum      | fail (§1.4)                                    | fail (§2.2)                                             | fail (§2.2)                                                    |
| Sidecar item          | fail (§1.4)                                    | partial: drops remote hrefs and other assets (§3.2)     | fail (§3.5)                                                    |
| Whole products        | **fails silently** (§3.5)                      | HTTPS only (§3.5)                                       | HTTPS and S3 (§3.3)                                            |
| All-in cost (§8.6)    | about 550-930 lines                            | about 380-600 lines (+40-70 token refresh)              | about 530-850 lines                                            |
| Ownership (§8.5)      | all transfer and auth code                     | workarounds on a pre-1.0 library, aiohttp stack         | two data models, growing key maps, second search per CDSE item |

### 6.2 Streaming track

| Format, source            | GDAL windowed                | odc-stac  | Fit (§4.2)                                                    |
| ------------------------- | ---------------------------- | --------- | ------------------------------------------------------------- |
| COG (PC; USGS Landsat)    | 1.7-3.5 s, 0.4-0.8% of bytes | 0.4-2.3 s | use: about 10 times faster than downloading                   |
| JP2 in SAFE (CDSE S2)     | 27-52 s, 2-3% of bytes       | 9-17 s    | avoid: saves bytes, not time; download or server-side instead |
| NetCDF in SEN3 (PC, CDSE) | desk only                    | desk only | avoid: small files, download them                             |

Both stream with the same GDAL settings (§4.1). Token lifetime over long reads is untested (S3, §4.2). USGS Landsat C2 L1 bands are COGs and the M2M signed URLs answer range requests (TASK-011 probe), so windowed reads should work there too (untested).

### 6.3 Server-side track

| Service      | Raw fidelity (§5.1)                                                 | Selects        | Auth (§5.2)                    | Fit                                                                     |
| ------------ | ------------------------------------------------------------------- | -------------- | ------------------------------ | ----------------------------------------------------------------------- |
| Sentinel Hub | S2 bit-identical (`harmonizeValues: false`); Landsat as reflectance | a day (mosaic) | client credentials or password | subsets of CDSE JP2 sources in 1-2 s; quota 10,000 requests per month   |
| Earth Engine | Landsat DN bit-identical; S2 harmonized only                        | a product      | ADC or service account         | subsets of Landsat and other EE collections; needs a registered project |
| openEO       | S2 harmonized; no Landsat L1                                        | a day (mosaic) | client credentials or password | processing workflows, not raw-file subsets                              |

### 6.4 Per-asset vs whole product

| Provider           | Per asset                       | Whole product             | Tools that handle it                                                      |
| ------------------ | ------------------------------- | ------------------------- | ------------------------------------------------------------------------- |
| Planetary Computer | yes: one file per asset         | not offered               | all three, per asset                                                      |
| CDSE (S1, S2, S3)  | yes: S3 hrefs, HTTPS alternates | `Product` zip, HTTPS only | baseline fails silently on products; stac-asset HTTPS; eodag HTTPS and S3 |
| CDSE Landsat C2 L1 | blocked                         | blocked                   | none (§3.3)                                                               |
| USGS M2M (Landsat) | yes: band files                 | `.tar` bundle             | M2M spike script both; eodag bundles only                                 |

Answer: per asset is the default, because whole products are 3 to 16 times the size of the bands a request needs (§3.3); whole products stay an option where offered (CDSE, USGS) for users who archive or reprocess everything.

### 6.5 Two paths: full product (A) and subset (B)

Path B writes native-grid subsets (no resampling) as COGs with the same sidecar format as path A (§4.2 S5), so both stay raw files on disk.

| Source, format           | Path A: full download                       | Path B: subset by time, bbox, bands                                                        |
| ------------------------ | ------------------------------------------- | ------------------------------------------------------------------------------------------ |
| PC COG (S2 L2A, S1, L2)  | per asset over HTTPS (§3.3)                 | client windowed reads, seconds per item (§4)                                               |
| PC NetCDF (S3 OLCI)      | per asset, small files (§3.3)               | download, then subset locally                                                              |
| CDSE S2 JP2              | per asset (S3 fastest), products over HTTPS | Sentinel Hub with raw values, 1-2 s, picks a day (§5); client windowed reads too slow (§4) |
| CDSE S3 OLCI NetCDF      | per asset or product (§3.3)                 | download, then subset locally                                                              |
| CDSE Landsat C2 L1       | blocked (§3.3)                              | Sentinel Hub, TOA reflectance only (§5)                                                    |
| USGS Landsat C2 L1 (COG) | M2M per band or bundle (§3.3)               | windowed reads on M2M signed URLs (untested); Earth Engine, identical DN (§5)              |

Recommendation: offer both paths behind one pystac API sharing one sidecar format. Path A is the base (every source has it except CDSE Landsat); path B is cheap only for COG sources and server-side services, so it should state per source which backend it uses.

### 6.6 Recommendation

**Build in-house (A), pystac-native**: download functions that take `pystac.Item`s and return local `pystac.Item`s with sidecars (the frozen stage 02 contract), replacing `StacSearch` download methods and, with `stac-architecture`, `Asset`.

Why:

- The hard parts are ours under every option: the USGS M2M client (no tool covers per-band downloads, §3.5), resume and checksums (no tool, §6.1), the sidecar with remote hrefs kept (B drops them, C has none), CDSE token refresh (unverified in B), and path B (GDAL or odc-stac, Sentinel Hub, Earth Engine clients).
- What B would give for free is transport for PC and CDSE HTTPS (§8.4: about 60-100 lines plus retries and concurrency), and it comes with an interrupt bug we must wrap, a signing workaround on a library internal, and a pre-1.0 dependency.
- With `Asset` retired (§8.1), consumers change the same way under every option, so I1 no longer separates them.

Trade-off accepted: about 100-330 more lines than B all-in (§8.6, B with token refresh), and owning retries, concurrency and token refresh.

Rejected: **B** for the reasons above; **C** because its product model breaks the pystac boundary (second search per CDSE item, key maps per collection) and it still leaves USGS bands, per-asset skip, resume and checksums to us.

Not part of the choice: odc-stac and the server-side clients are path B backends, used under every option (`stac-architecture` stage 03 evaluates odc-stac).

### 6.7 Findings that need HPC confirmation

- S3 egress from HPC nodes (CDSE S3 path, the fastest CDSE route; PLAN.md Parking Lot).
- Internet on compute nodes: DRAC Fir only, Mila jobs only; other DRAC clusters download on login nodes, where CPU and time limits apply to long whole-product downloads.
- Reachability of USGS M2M, Sentinel Hub, openEO and Earth Engine from cluster IPs and proxies.
- GDAL range reads through cluster proxies, and token expiry during long streamed reads (§4.2 S3).
- Disk and inode use of whole products (1-1.3 GB each, eodag doubles it) on scratch.

## 7. Draft stage 02 contract

Decided with the user on 2026-12-22 (TASK-008). Signatures and shapes only; names marked "(DESIGN)" are settled in the stage 02 DESIGN. Respects the frozen 01 → 02 contract: raw files on disk, pystac at the boundary, an HTTPS path for every source, local sidecar items with original asset keys and `proj:*` / raster metadata.

### 7.1 Scope

- **Stage 02 is path A** (full download: assets or whole products). Path B (subset by time, bbox and bands, native-grid COGs with the same sidecar) becomes stage 03, after `stac-architecture` stage 03 picks the assembly tool.
- **First sources:** PC S2 L2A, S1 GRD, Landsat C2 L2, S3 OLCI L2; CDSE S2 L1C / L2A, S3 OLCI L1, S1 GRD (COG, checked in §3.3, R9); USGS Landsat C2 L1 through M2M.
- **CDSE transfer:** HTTPS by default (`alternate.https` + bearer token); S3 opt-in where egress is known to work. Whole products are HTTPS only.

### 7.2 Public API

Stateless functions in `geospatial_tools.stac.download`, with plain keyword parameters so a later job config can map onto them. Asset keys are `str`, so the catalog StrEnums pass through unchanged.

```python
def download_items(
    items: Iterable[pystac.Item],
    asset_keys: Sequence[str] | Mapping[str, Sequence[str]],  # one list, or {collection id: keys}
    out_dir: Path,
    granularity: Literal["asset", "product"] = "asset",
    transfer: Literal["https", "s3"] = "https",
    extract: bool = False,  # unpack whole products next to the archive
    catalog: str | None = None,  # overrides detection from the item's links
    credentials: Mapping[str, object] | None = None,  # per-catalog settings objects (DESIGN)
    max_workers: int | None = None,  # lowers the per-provider caps
) -> DownloadResult: ...


@dataclass(frozen=True)
class DownloadFailure:
    item_id: str
    asset_key: str
    reason: str
    retryable: bool


@dataclass(frozen=True)
class DownloadResult:
    items: pystac.ItemCollection  # local items, sidecars written
    failures: list[DownloadFailure]
    manifest_path: Path

    def raise_for_failures(self) -> None: ...  # raises DownloadError listing the failures
```

- **Provider detection:** from the item's root or self link (PC, CDSE, USGS catalog URLs); `catalog=` overrides it for items read from files without links.
- **Input validation before any transfer:** a collection missing from an `asset_keys` mapping, an unknown catalog, or missing credentials raise immediately. An item without a requested key becomes a non-retryable failure.

### 7.3 On-disk layout

```text
<out_dir>/
  manifest.json                     # ItemCollection of this call's local items
  <collection id>/<item id>/
    <original file name>            # per asset: last path segment of the href
    <item id>.zip | <item id>.tar   # granularity="product" (CDSE OData "$value" renamed to <item id>.zip)
    <product folder>/               # extract=True only
    <item id>.json                  # sidecar
```

### 7.4 Sidecar item

- Clone of the source item. `assets` lists the downloaded assets plus thumbnail and metadata assets (downloaded too, for inspection), with original keys and relative local hrefs.
- Each local asset keeps its remote origin in `alternate` (alternate-assets extension), with query strings removed: no SAS signature or signed M2M URL is ever written. The item gets a `via` link to the source item.
- Metadata gaps are filled from the downloaded file's header, never overwriting provider values: `data_type`, `nodata`, `proj:code`, `proj:shape`, `proj:transform`, `file:size`. GCP-georeferenced files (S1 GRD, §4.3) get no invented CRS or transform. The projection, raster, file and alternate-assets extensions are declared so `odc.stac.load()` reads them (§4.3).
- Whole products: the product asset (original key, e.g. CDSE `Product`) points to the local archive; `extract=True` adds band assets with their original keys pointing inside the extracted folder, matched by the path in the source href (DESIGN).

### 7.5 Error behavior

- **Transient errors** (HTTP 429, 5xx, timeouts, connection resets) retry with exponential backoff, honoring `Retry-After` (default 5 attempts), then get one more pass at the end of the call, after the other assets.
- **Auth errors:** HTTP 401 refreshes the CDSE token once; a PC 403 re-signs the href once.
- **Permanent errors** (HTTP 403 forbidden, e.g. CDSE Landsat L1; 404; missing asset key) fail fast as non-retryable failures with the provider's message.
- **Per-asset failures never raise**: they are listed in `DownloadResult.failures`; `raise_for_failures()` is there for callers who want an exception.
- **Writes are atomic** (temp file in the target folder, then rename). Sizes are checked against `file:size` or `Content-Length`, and checksums against `file:checksum` when the catalog gives one (CDSE multihash: MD5 on products, SHA3-256 on assets). A mismatch deletes the file and retries.
- **Reruns** skip files that exist and pass the size (and checksum) check, retry the rest, and rewrite the sidecars. Interrupted files restart from zero (resume is in the Parking Lot).
- **Logging:** stdlib `logging` (PLAN.md §3); hrefs are logged without query strings.

### 7.6 Auth configuration

Kept in the existing auth modules (`copernicus/auth.py`, `usgs_landsat/auth.py`), extended with a pydantic-settings model each (new dependency) and the spike findings. Resolution order: explicit arguments, then environment variables, then `.env`, then a prompt only in an interactive session (TTY or Jupyter kernel), otherwise an error naming the missing variable.

| Provider | Variables                                                              | Behavior                                                                                                          |
| -------- | ---------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| PC       | none                                                                   | Sign hrefs at download time, not at search time (SAS tokens expire, §2.1)                                         |
| CDSE     | `COPERNICUS_USERNAME`, `COPERNICUS_PASSWORD`                           | `cdse-public` password grant; refresh before the 10-minute expiry and on 401                                      |
| CDSE S3  | `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `COPERNICUS_S3_ENDPOINT` | Only with `transfer="s3"`; no eager client at import or `StacSearch` init                                         |
| USGS     | `USGS_USERNAME`, `USGS_TOKEN`                                          | M2M `login-token`, scene list, `download-request`, plain GET on the signed URL, logout; needs M2M download access |

### 7.7 Concurrency

A thread pool over (item, asset) pairs with per-provider caps: CDSE 4 (connection quota), USGS 2, PC 8. `max_workers` lowers them (login nodes).

### 7.8 Current API during the transition

`StacSearch.download_*`, `AbstractStacWrapper.download` and `download_and_process_sentinel2_asset` become thin wrappers: they call `download_items` and build `Asset` from the returned local items. Provider branches, `download_url_s3` and the eager S3 client go. `stac-architecture` removes the wrappers when it retires `Asset`.

### 7.9 Delivery

Three PRs, one provider slice each, about 1,300 counted lines in total:

| PR  | Content                                                                                                                          | Estimate |
| --- | -------------------------------------------------------------------------------------------------------------------------------- | -------- |
| 1   | Core: `download_items`, layout, sidecar and metadata fill, atomic writes, size and checksum, retries, thread pool; PC end to end | 450-600  |
| 2   | CDSE: auth settings, token refresh, HTTPS default, S3 opt-in, whole products and `extract`                                       | 350-450  |
| 3   | USGS M2M client; thin wrappers over the current API                                                                              | 300-400  |

Tests: integration tests against a local HTTP server fixture (real files in `tmp_path`) for retries, atomic writes, integrity, sidecars and reruns; a patched boto3 client for S3; one online test per provider, skipped without credentials.

### 7.10 Cross-plan items (`stac-architecture`)

- Its stage 01 (sensor module moves) merges before stage 02 edits `src/`; stage 02 DESIGN can start now.
- Its stage 02 should provide project-wide canonical band StrEnums mapped to each catalog's enum; download takes the resolved keys.
- Its stage 05 default "Landsat L1 from Copernicus" no longer holds: CDSE blocks the download (§3.3); the raw-file source is USGS M2M (§3.5).
- Path B (stage 03 here) and its stage 04 both build on odc-stac: path B on the native grid from remote items, its stage 04 on a target grid from local items.

## 8. Integration: consumers and adopt vs build

Code read at commit `7ddfefc` (2026-12-22). Line numbers below are at that commit. Options compared: **A** keep and extend the baseline, **B** wrap stac-asset behind the current API, **C** wrap eodag behind the current API. Estimates are counted-line ranges (tests included, docs excluded), from the code read here and the behavior measured in §3; they are planning figures, not commitments.

### 8.1 What consumes downloaded products

The downstream contract is narrow: **per item, a map from STAC asset key to one local file path**, held by `Asset` / `AssetSubItem`. Everything after the download (merge, reproject, clip, display) works on those paths.

| Consumer                                                                     | Where                                                                              | Relies on                                                                                                                                                             |
| ---------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Asset`, `AssetSubItem`                                                      | `stac/core.py:175-411`                                                             | `asset[key].filename` per band (`__getitem__`, `core.py:245`); bands as single-file rasters on one grid                                                               |
| `Asset.merge_asset`, `reproject_merged_asset`                                | `core.py:279`, `core.py:322`                                                       | Band paths readable by rasterio with the same shape and CRS (`raster.merge_raster_bands`, `raster.py:248`, takes metadata from the first file)                        |
| `StacSearch.download_search_results` and siblings                            | `core.py:846`, `879`, `902`                                                        | Return `list[Asset]`; called by everything below                                                                                                                      |
| `AbstractStacWrapper.download` and S1 / S3 overrides                         | `core.py:1031`; `planetary_computer/sentinel_1.py:155-167`, `sentinel_3.py:96-107` | Asset keys as in the STAC item (S1 / S3 lowercase them first)                                                                                                         |
| `download_and_process_sentinel2_asset`                                       | `planetary_computer/sentinel_2.py:550-620`                                         | `list[Asset]` from `download_search_results` (`:606`), then `merge_asset` (`:609`); skips work when `<base>/<id>_merged.tif` or `_reprojected.tif` exist (`:583-600`) |
| `scripts/sentinel_2_search_and_process/download_and_process.py`              | `:47-49`, `:104`                                                                   | `Asset.asset_id`, `Asset.reprojected_asset_path`; bands `B02`, `B03`, `B04`, `B08`, `visual`                                                                          |
| Notebook `copernicus_sentinel2_exploration` (+ `tests/test_notebooks/` copy) | cells 10-11                                                                        | `download_search_results`, `downloaded_assets[0][CopernicusS2Band.TCI].filename` (CDSE key names)                                                                     |
| Notebook `planetary_computer_sentinel2_exploration` (+ test copy)            | cells 43-47                                                                        | `download_and_process_sentinel2_asset`, `Asset(reprojected_asset=...)`                                                                                                |
| Notebook `stac_api_tools` (+ test copy)                                      | cells 6-10                                                                         | `download_best_cloud_cover_result`, `merge_asset`, `reproject_merged_asset`                                                                                           |
| `tests/test_copernicus.py` (online)                                          | `:189-196`                                                                         | `asset[CopernicusS2Band.B04_10m].filename` exists and is non-empty                                                                                                    |
| `tests/test_stac.py`                                                         | `:159-174`                                                                         | Patches `geospatial_tools.stac.core.download_stac_asset`                                                                                                              |
| `tests/test_planetary_computer_sentinel1.py`, `..._sentinel3.py`             | `:122-152`, `:86-88`                                                               | Mock `download_search_results`, assert lowercased band keys                                                                                                           |
| `tests/test_s3_utils.py`                                                     | whole file                                                                         | `parse_s3_url`, `get_s3_client`                                                                                                                                       |

No consumer reads whole products: whole-product download is a new feature under every option. File names of downloaded bands are not relied on by any consumer (merge and reproject write their own `<id>_merged.tif` / `<id>_reprojected.tif`).

**Planned downstream consumer (`stac-architecture` stage 04, added 2026-12-22):** unless stage 01 research or `stac-architecture` stage 03 pushes another way, the target architecture retires `Asset` / `AssetSubItem` in favor of `pystac.Item` + `odc.stac.load()`, writing COG and Zarr outputs with local STAC items (PyTorch/TorchGeo-compatible, with `stac-geoparquet` as the future bulk index). Download stage 02 therefore returns **local `pystac.Item` objects + sidecar JSONs** (local hrefs, original STAC asset keys, intact `proj:*` / `raster:bands` metadata) rather than preserving `Asset` as the long-term API. Sidecar completeness shifts from nice-to-have to a Frozen stage 02 requirement for TASK-007 and TASK-008: Option A builds sidecar writing in 40-70 lines (preserving remote hrefs in `alternate`), Option B (`stac-asset`) writes sidecars automatically (dropping remote hrefs and unrequested assets), and Option C (`eodag`) writes no sidecar and renames asset keys.

### 8.2 I1: consumer impact per option

| Consumer                                          | A: extend baseline | B: wrap stac-asset                                                                                | C: wrap eodag                                                                                                               |
| ------------------------------------------------- | ------------------ | ------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| `Asset` and merge / reproject                     | works              | works: build `Asset` from the returned item's local hrefs, same keys                              | adapt: map eodag keys back to STAC keys (§3.5); CDSE over HTTPS returns a whole SAFE, so band paths must be found inside it |
| `download_*` methods, wrappers, S1 / S3 overrides | works              | works (internals replaced)                                                                        | works (internals replaced), plus a second search per CDSE item                                                              |
| `download_and_process_sentinel2_asset`, script    | works              | works; band files move from `<base>/<id>_<key>.<ext>` to `<base>/<id>/<original name>` (cosmetic) | works once keys are mapped                                                                                                  |
| Notebooks and notebook tests                      | works              | works; printed paths change, so nbval outputs may need re-sanitizing                              | works with key maps; CDSE notebook downloads whole products over HTTPS unless forced to S3                                  |
| `test_copernicus.py` (online)                     | works              | works                                                                                             | adapt (key `B04_10m` vs eodag `B04`)                                                                                        |
| `test_stac.py` (patches `download_stac_asset`)    | works              | **breaks**: patch target removed, test rewritten at the new boundary                              | **breaks**, same                                                                                                            |
| S1 / S3 wrapper unit tests                        | works              | works                                                                                             | works                                                                                                                       |
| `test_s3_utils.py`                                | works              | **breaks** if `parse_s3_url` / `get_s3_client` are deleted                                        | **breaks**, same                                                                                                            |

### 8.3 I2: changes to adopt a library

**B: stac-asset** (adds 14 packages: aiohttp, aiobotocore and their dependencies; resolves cleanly on Python 3.13).

- Replace `download_stac_asset` and the provider branches in `_download_assets` with one `Config` per catalog (PC default; CDSE `alternate_assets=["https"]` with OAuth2 password grant, or S3 with `s3_requester_pays=True`; USGS untested): 60-100 lines.
- Own workarounds (§3.5): download into a temporary folder and move files only after the call succeeds (truncated files otherwise survive), raise `http_client_timeout` for large files, cap concurrency at 4 for CDSE: 40-70 lines.
- Build `Asset` from the returned item; write the sidecar it already produces: 20-30 lines.
- Delete `download_url_s3`, `parse_s3_url`, `get_s3_client` and the eager S3 client: negative lines, plus rewriting `test_stac.py` and dropping `test_s3_utils.py`.
- Tests at the new boundary (local HTTP server fixture or a patched stac-asset client): 100-150 lines.
- **Total: about 250-400 counted lines, 1 PR.** Whole-product download is then the `Product` asset (HTTPS only).

**C: eodag** (adds 10 packages, incl. `lxml`, `cryptography`, `pydantic-settings`; resolves cleanly on Python 3.13).

- pystac → `EOProduct`: `from_pystac` for PC, search by id with a STAC-to-eodag collection map for CDSE: 60-90 lines.
- Asset key maps per collection, both directions (eodag ↔ STAC keys): 40-80 lines, growing with every collection.
- CDSE asset-level: force `cop_dataspace_s3`, or find band files inside the SAFE / SEN3 product per collection: 50-100 lines.
- Own skip-if-exists for per-asset downloads (eodag downloads again into a second layout): 20-40 lines.
- Credential mapping to `EODAG__...` names, `Asset` construction from eodag's layout: 40-60 lines.
- Same deletions and test rewrites as B; tests: 150-200 lines.
- **Total: about 400-650 counted lines, 1-2 PRs.** Whole products work on HTTPS and S3 out of the box.

### 8.4 I3: build the missing features in-house (option A)

Each line: feature, counted lines including tests, risk. "Covered by" names what B or C would give for free. Tests per feature: HTTP features against a local HTTP server fixture, S3 features against a patched boto3 client, size and checksum checks on files in `tmp_path`.

| Feature                                                       | Lines             | Risk   | Notes                                                                                                       | Covered by                                   |
| ------------------------------------------------------------- | ----------------- | ------ | ----------------------------------------------------------------------------------------------------------- | -------------------------------------------- |
| CDSE HTTPS via `alternate.https` + bearer token               | 60-100            | low    | Token is already fetched (§1.3); range requests supported                                                   | B (config), C (OData)                        |
| CDSE token refresh (10-minute tokens)                         | 40-70             | medium | Needed for long runs and parallel downloads                                                                 | B (OAuth2 middleware; refresh unverified), C |
| Download retries with backoff                                 | 40-70             | low    | `urllib3` `Retry` on the session; boto3 retry config                                                        | B, C (partly)                                |
| Parallel downloads with a per-provider cap                    | 80-130            | medium | Thread pool over (item, asset); CDSE cap 4; shared token and error aggregation                              | B, C                                         |
| Atomic writes on S3                                           | 20-40             | low    | HTTP already writes `.partial` then renames                                                                 | C (products)                                 |
| Skip existing on S3, size check against `file:size`           | 40-60             | low    | CDSE has `file:size`; PC does not                                                                           | B (existence only), C (products)             |
| Resume with HTTP `Range` from `.partial`                      | 80-120            | medium | CDSE answered 206 to a range request (TASK-004 setup); PC Azure Blob ranges unverified                      | none                                         |
| Checksum verification                                         | 50-80             | medium | CDSE `file:checksum` is multihash: MD5 on products (`d510...`), SHA3-256 on assets (`1620...`); PC has none | none                                         |
| Sidecar item JSON with local hrefs                            | 40-70             | low    | `pystac.Item.clone`, rewrite hrefs, keep remote hrefs as `alternate`                                        | B (drops remote hrefs)                       |
| Whole-product download (CDSE `Product` zip, optional extract) | 50-90             | low    | Reuses the HTTPS + token path                                                                               | B (HTTPS), C                                 |
| Consistent error contract (no raise-vs-`None` split)          | 30-60             | low    | Fixes KNOWLEDGE.md "one failed band aborts the batch"                                                       | B, C                                         |
| Re-sign PC hrefs at download time                             | 20-40             | low    | SAS expiry observed at 45 min (§2.1)                                                                        | B, C                                         |
| **Total**                                                     | **about 550-930** |        | 3 PRs of about 200-310 lines each if split by feature                                                       |                                              |

### 8.5 I4: what we own afterwards

- **A:** all provider auth and transfer code, as today, but no third-party behavior to work around. Every new provider is our code (about 60-120 lines each). Provider changes (CDSE, PC SAS) hit us directly.
- **B:** per-catalog `Config`, the atomic-write wrapper, and the requester-pays signing workaround, which depends on a stac-asset internal (`s3_client.py:142-145`). Exposure to a pre-1.0 library with past breaking changes (§2.2). The aiohttp stack enters the project.
- **C:** two data models (STAC and `EOProduct`), key maps and collection maps that grow with every collection, eodag provider configuration, and per-provider behavior differences (§3.5). Its own search runs a second time for every CDSE item (rate-limit exposure, §2.1).

### 8.6 Summary

|                   | A: extend baseline         | B: wrap stac-asset                                                                                                                    | C: wrap eodag                                                    |
| ----------------- | -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| I1 consumers      | none change                | `Asset` built from local hrefs; `test_stac.py`, `test_s3_utils.py` rewritten                                                          | key maps, SAFE band discovery for CDSE HTTPS; same test rewrites |
| I2 adoption       | -                          | about 250-400 lines, 1 PR, +14 packages                                                                                               | about 400-650 lines, 1-2 PRs, +10 packages                       |
| I3 still to build | about 550-930 lines, 3 PRs | resume (80-120), checksums (50-80); token refresh (40-70) only if stac-asset does not refresh (unverified); safe writes already in I2 | resume (80-120), checksums (50-80); per-asset skip already in I2 |
| All-in (I2 + I3)  | about 550-930 lines        | about 380-600 lines (+40-70 for token refresh)                                                                                        | about 530-850 lines                                              |
| I4 ownership      | all transfer and auth code | config + workarounds on a pre-1.0 library                                                                                             | two models, growing maps, second search                          |
| Whole products    | build (50-90 lines)        | HTTPS only                                                                                                                            | HTTPS and S3                                                     |
