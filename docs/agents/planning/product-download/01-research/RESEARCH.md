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

Candidates scored on paper against DESIGN.md criteria; format inventory per spike row; proposed shortlist. Filled in TASK-002.

## 3. Download spikes

Local download results per tool, row, granularity and transfer. Filled in TASK-003 and TASK-004.

## 4. Streaming spikes

Windowed and lazy read results per source format (S1-S5). Filled in TASK-005.

## 5. Server-side spikes

openEO, Sentinel Hub and Earth Engine results (V1-V4). Filled in TASK-006.

## 6. Scoring and recommendation

Comparison per track and the recommended option. Filled in TASK-007.

## 7. Draft stage 02 contract

Inputs, outputs, errors and auth for stage 02. Filled in TASK-008.
