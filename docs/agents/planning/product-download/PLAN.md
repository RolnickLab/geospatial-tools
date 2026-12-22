# PLAN: Product download (research, then implementation)

## 1. Problem & Why

Downloading STAC search results is a local implementation (`StacSearch._download_assets` and `download_stac_asset` in `src/geospatial_tools/stac/core.py`) that grows one provider branch at a time (PC SAS signing, CDSE token + S3, USGS session). Each new source or processing level adds auth and transfer code we maintain alone, and USGS downloads are still blocked. Mature tools now exist (stac-asset, odc-stac, stackstac, eodag, rslearn / OlmoEarth); we have not checked whether they cover our needs better. STAC is also designed for cloud-native streaming (range reads on COG / Zarr), which could replace some whole-file downloads; we have not assessed where that fits. We need a documented build-vs-adopt decision before investing further.

## 2. Outcome & Success Criteria

- [x] `01-research/RESEARCH.md` documents the current implementation, every candidate, and a score against the shared criteria (Section 3 of RESEARCH.md).
- [x] Spikes show, for the top 2-3 candidates, which source/level combinations download locally (HTTPS and S3 tested separately).
- [x] RESEARCH.md states where streaming access (windowed or lazy remote reads) beats whole-file download, per source format, with local spike evidence and documented HPC limits.
- [x] RESEARCH.md maps every consumer of downloaded products in the repo and estimates, per option, the repo changes needed to adopt a library against the work to build the missing features in-house.
- [x] The user picks one option (keep local, wrap a library behind a pystac-based API, or migrate) and it is recorded in Decisions & Learnings.
- [ ] Stage 02 delivers raw files on disk for the chosen sources and levels, through an API that takes and returns pystac objects.

## 3. Constraints

- Primary product: raw files on disk that users preprocess or tile later, possibly several ways for different models.
- Public API may change, but stays a wrapper around pystac (input: `pystac.Item` / search results).
- Sources: Planetary Computer, Copernicus CDSE, USGS; several processing levels (e.g. S2 L1C/L2A, S1 GRD, S3 L1/L2, Landsat C2 L1/L2).
- Runs on local hardware and HPC clusters. DRAC: Fir compute nodes have internet; other DRAC clusters download on login nodes only. Mila: forbidden on login nodes, must run in an (interactive) job.
- Formats are dictated by each provider per level; we handle whatever the only or best source serves.
- S3 egress from HPC is untested: every source needs a working HTTPS path; S3 is a bonus once proven.
- Existing stack: pystac-client, rasterio, xarray, dask, numpy 2.4. New deps must not conflict.
- Stdlib `logging` in `stac/` today (matches add-landsat plan); keep unless the stage 02 design changes it.

## 4. Non-goals

- No `src/` changes in stage 01. Spike scripts are committed under `01-research/spikes/` and never imported by `src/`.
- No server-side processing services (openEO, Sentinel Hub, Earth Engine) as the primary path; tested for comparison.
- Analysis-ready arrays / ML patches are not the primary product (see Parking Lot).

## 5. Stages

| #   | Slug          | Goal                                                                                                                                                                       | Done when                                                                                                             | Depends on                 | Status |
| --- | ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- | -------------------------- | ------ |
| 01  | research      | Document download options and recommend build vs adopt                                                                                                                     | RESEARCH.md approved and decision recorded in Section 9                                                               | -                          | done   |
| 02  | download-impl | Implement raw-file download per the stage 01 decision                                                                                                                      | Chosen sources/levels download to disk via the new pystac API                                                         | 01, `stac-architecture` 01 | next   |
| 03  | subset-impl   | Path B: subsets by time, bbox and bands as native-grid COGs with the same sidecar (client windowed reads for COGs, Sentinel Hub / Earth Engine for JP2 and closed sources) | Every stage 02 source has a working path B backend writing native-grid COGs with sidecars through the same pystac API | 02, `stac-architecture` 03 | later  |

Estimates: 01 is docs only (0 counted lines). 02 about 1,300 counted lines in 3 PRs, one provider slice each (RESEARCH.md §7.9). 03 unknown until its Phase 0.

Stage 01 is research, not code: it gets `01-research/DESIGN.md` (research protocol) and `01-research/tasks/`, no SPEC.

## 6. Stage Contracts

### 01 → 02

- **01 provides:** `RESEARCH.md` with scored candidates, spike evidence per source/level/auth, a consumer map with adopt-vs-build estimates, a recommended option, and a draft download contract (inputs, output file layout, error behavior).
- **02 requires of 01:** Local evidence that each in-scope source works over HTTPS, and whether S3 works too; a list of findings that still need HPC confirmation; per-provider auth requirements; whether the chosen tool keeps pystac types at its boundary.
- **Frozen:** Raw files on disk as the product; pystac at the API boundary; an HTTPS path for every source; local sidecar `pystac.Item` JSONs with asset hrefs rewritten to local paths, original STAC asset keys preserved, and `proj:*` / `raster:bands` metadata intact (required downstream by `stac-architecture` stage 04 for `odc.stac.load()` by-product stacking and by-cube mosaicking/timeseries).
- **Open:** Exact public API shape, on-disk directory layout and naming (including sidecar filename and whether remote hrefs are kept in `alternate`), and which sources/levels ship first. **Resolved 2026-12-22** in RESEARCH.md §7 (draft contract, user decisions in §9).
- **Delivered check (2026-12-22):** HTTPS evidence for every first source (§3.3, R9 for CDSE S1, TASK-011 for USGS), S3 evidence for CDSE (§3.3), HPC findings (§6.7), per-provider auth (§7.6), and the tool boundary answer (option A keeps pystac types, §6.6).

### 02 → 03

- **02 provides:** `geospatial_tools.stac.download` with `download_items` and `DownloadResult`, the on-disk layout and sidecar format (RESEARCH.md §7.3-7.4), provider detection, and the extended auth modules.
- **Frozen:** one sidecar format for both paths (local hrefs, original keys, `alternate` remote origin, `via` link, metadata filled from the file).
- **Open:** path B function signature, and which backend each source uses.

### Shared stage order (with `stac-architecture`)

| Order | Plan                | Stage                                                                     | Waits for                                     |
| ----- | ------------------- | ------------------------------------------------------------------------- | --------------------------------------------- |
| 1     | `stac-architecture` | 01 sensor-layout                                                          | -                                             |
| 2     | `product-download`  | 02 download-impl (DESIGN may start before 1 merges; `src/` changes after) | `stac-architecture` 01                        |
| 2     | `stac-architecture` | 02 sentinel2-multi-catalog; 03 grid-assembly-trial (parallel-ok)          | 01                                            |
| 3     | `stac-architecture` | 04 product-and-cube-assembly                                              | 03, 02                                        |
| 3     | `product-download`  | 03 subset-impl                                                            | `product-download` 02, `stac-architecture` 03 |
| 4     | `stac-architecture` | 05 landsat-multi-catalog (Landsat L1 from USGS M2M), 06 snowgalileo-proof | 04, `product-download` 02                     |

### Cross-plan boundaries (`stac-architecture`)

- **`stac-architecture` 01 → `product-download` 02:** `stac-architecture` stage 01 moves sensor modules up to `stac/` before stage 02 edits `src/`.
- **`stac-architecture` 02 → `product-download` 02:** sensor search provides `list[pystac.Item]` plus resolved catalog-specific STAC asset keys.
- **`product-download` 02 → `stac-architecture` 04, 05, 06:** delivers raw files plus local sidecar `pystac.Item` JSONs so assembly can feed them directly to `odc.stac.load()` (emitting COG/Zarr + local STAC items for downstream PyTorch/TorchGeo use, with `stac-geoparquet` as the future bulk index format). Target direction retires legacy `Asset` / `AssetSubItem` (pending research/stage 03 findings), so stage 02's new download API can return local `pystac.Item` objects directly.

## 7. Parking Lot

- Bulk item handling at scale (rustac, stac-geoparquet).
- HPC validation of the chosen approach (non-Fir DRAC login node, Fir compute job, Mila job); stage 01 tests locally only.
- Scaled-up tests (more items, throughput) on the final candidates.
- HTTP Range resume of interrupted downloads (`.partial` continued with `Range`; about 80-120 lines), deferred from stage 02.
- Non-STAC coordinator: a layer above `stac.download` that coordinates downloads across clients (STAC, ERA5 / CDS, others) and feeds cubes.

## 8. Open Questions

- [x] USGS M2M access for Landsat C2 L1 raw files: activate the M2M download role on the USGS ERS account and create an application token (owner: user, done 2026-12-22), then integrate the token and spike R6 from USGS (owner: agent, TASK-011; blocks: a raw-file Landsat 8/9 L1 source, `stac-architecture` stage 05).

## 9. Decisions & Learnings

- 2026-12-18: Primary product is raw files on disk; ARD / ML patches are secondary, possibly a parallel product.
- 2026-12-18: Public API may change but must stay a pystac wrapper.
- 2026-12-18: Targets local hardware and HPC. DRAC: Fir compute nodes have internet, other clusters download on login nodes; Mila downloads in jobs only.
- 2026-12-18: S3 egress from HPC untested; spikes test S3 and HTTPS. Current CDSE path is boto3 S3 (`stac/utils.py:125`), so it needs an HTTPS fallback (e.g. OData) if S3 fails.
- 2026-12-18: ARD / ML patches moved to Parking Lot; plan has two stages.
- 2026-12-18: Stage 01 uses DESIGN.md and tasks, no SPEC.
- 2026-12-18: Spike scripts committed; 3 items per spike row; Sentinel-3 added to spikes; server-side services get test downloads.
- 2026-12-18: USGS Landsat C2 L1 is desk-only unless another source is found; Landsat spikes use PC Level-2.
- 2026-12-18: Stage 01 spikes run locally only; HPC validation moved to Parking Lot.
- 2026-12-18: Spikes test both per-asset and whole-product download when a provider offers both.
- 2026-12-18: Every spike ships with a how-to in `01-research/spikes/README.md` so reviewers can run it manually.
- 2026-12-18: Stage 01 DESIGN, spike conventions (DESIGN.md §2) and tasks approved; 3 PRs planned (TASK-001 to 003, TASK-004, TASK-005 to 008). Amended 2026-12-21: TASK-009 (adopt vs build) joins the TASK-004 PR, on branch `stac-download-research-spikes`. PR #45 merged first, so this PR targets `main`.
- 2026-12-18: PR #45 (branch `stac-download-research`) holds the plan and TASK-001 to 003; stop and wrap it up after TASK-003, then open new PRs for TASK-004 onward.
- 2026-12-21: Download shortlist approved: baseline, stac-asset (tracer bullet), eodag. stackstac desk-only. R7 moved to PC `sentinel-3-olci-wfr-l2-netcdf` (PC has no OLCI L1).
- 2026-12-18: Streaming access (windowed / lazy remote reads) added to stage 01 research scope; it is evaluated as a second access mode, not a replacement for the raw-files product.
- 2026-12-22: Cross-plan input from `stac-architecture`: target direction (pending research and stage 03 findings) retires `Asset` / `AssetSubItem` in favor of `pystac.Item` + `odc.stac.load()` outputting COGs and Zarrs with local sidecar `pystac.Item` JSONs (compatible with PyTorch/TorchGeo and future `stac-geoparquet` bulk indexing). Local sidecar `pystac.Item` JSONs with local hrefs, original STAC asset keys, and intact `proj:*` / `raster:bands` metadata are Frozen in §6. Consequence for `StacSearch` (`stac/core.py`): once stage 02 extracts transfer logic and retires `Asset`, `StacSearch` narrows to a pure STAC search client (dropping eager S3 client and download asset caches). Also added CDSE `landsat-c2-l1-oli-tirs` as an untested R6 candidate (§8) and noted that `stac-architecture` stage 03 covers `odc-stac` / `rslearn` cube evaluation.
- 2026-12-22: CDSE `landsat-c2-l1-oli-tirs` starts 2014-12-14 and has 3 Landsat 8/9 L1TP items over the spike AOI in July 2024, so R6 moves to CDSE (TASK-010, run before TASK-005). TASK-010 and TASK-005 to 008 form the third PR, on branch `stac-download-research-3`.
- 2026-12-22 (TASK-010): CDSE Landsat C2 L1 cannot be downloaded with a general account (HTTP 403 `DAT-ZIP-608`, S3 `AccessDenied`); download is reserved for Copernicus Services and Collaborative Ground Segments. Closes the open question: no free Landsat 8/9 L1 raw-file source is known; openEO and Sentinel Hub process it server-side for all users. This is the answer `stac-architecture` stage 05 was blocked on.
- 2026-12-22: R6 Landsat L1 added to TASK-006 (openEO, Sentinel Hub, Earth Engine). USGS M2M (account activation, then token integration and an R6 spike) is the remaining raw-file route; tracked in Open Questions.
- 2026-12-22: USGS M2M download works with the user's ERS account (permissions `user`, `download`, `order`): `download-request` returns signed `landsatlook.usgs.gov` URLs for per-band files and the product bundle, readable with a plain GET. USGS M2M is a raw-file Landsat 8/9 L1 source; the R6 USGS spike remains (Open Questions). Token setup documented in the root `README.md`.
- 2026-12-22: R6 USGS M2M spike added as TASK-011 (new script and eodag `usgs` provider), in PR 3 before TASK-006. The user accepted PR 3 going to about 840 counted lines (over the 800 recommended limit, under the 1200 cap) so TASK-007 scores R6 with a raw-file source.
- 2026-12-22 (TASK-011): USGS M2M is the raw-file Landsat 8/9 L1 source: per-band files and bundles download with a free ERS account once M2M download access is granted (HTTPS only). eodag `usgs` fetches bundles only and re-downloads on rerun; stac-asset and the baseline cannot pass the STAC href login redirect. Closes the USGS M2M open question; answers `stac-architecture` stage 05's need for a raw Landsat L1 source.
- 2026-12-22: Evaluate a two-path design in TASK-007 / TASK-008: (A) full product download, (B) subset by time, bbox and bands, written as native-grid raw files with the same sidecar format. Which path is cheap depends on the source format (COG streams well, JP2 in SAFE does not, §4). ESPA dropped (Level-2 only, per scene, no mosaics). Windowed reads on M2M signed URLs are a candidate path B source for Landsat L1.
- 2026-12-22: PR split: PR 3 (`stac-download-research-3`) ends at TASK-011 (about 625 counted lines); TASK-006 to TASK-008 move to PR 4 on `stac-download-research-4`, so neither PR passes 800.
- 2026-12-22 (TASK-007): User accepted option A, built in-house and pystac-native (items in, local items with sidecars out; replaces `StacSearch` download methods and, with `stac-architecture`, `Asset`), and offering both paths (full product, subset) behind one pystac API with one sidecar format. Per asset is the default granularity; whole products stay an option on CDSE and USGS. odc-stac and server-side clients are path B backends, outside the A/B/C choice.
- 2026-12-22 (TASK-008, stage 01 closed): User decisions for stage 02, drafted in RESEARCH.md §7: path A in stage 02, path B as stage 03 after `stac-architecture` 03; first sources PC (S2 L2A, S1 GRD, Landsat L2, S3 OLCI L2), CDSE (S2 L1C/L2A, S3 OLCI L1, S1 GRD), USGS Landsat C2 L1 via M2M; CDSE HTTPS default with S3 opt-in; stateless functions in `geospatial_tools.stac.download` (patterns may later become classes; a pydantic job config is parked in `stac-architecture`); asset keys as a list or a mapping by collection id, never renamed (canonical band StrEnums requested from `stac-architecture` stage 02); `DownloadResult` (ItemCollection plus failures, manifest saved); layout `<out>/<collection>/<item id>/` with `<item id>.json` sidecar; sidecars keep downloaded, thumbnail and metadata assets, remote origin in `alternate` and a `via` link, metadata gaps filled from the file; retries with backoff plus a second pass, size and checksum checks, no resume; whole products kept as archives, extraction optional; credentials in the existing auth modules with pydantic-settings, order arguments, env, `.env`, interactive prompt, error; provider detection from item links with a `catalog=` override; thread pool with per-provider caps; current API kept as thin wrappers until `Asset` retires; tests on a local HTTP server plus one online test per provider; 3 PRs by provider slice. Plans stay separate with a shared stage order (§6).
- 2026-12-22: CDSE S1 GRD checked before freezing the contract (R9): COGs with GCPs only (no CRS), so sidecar metadata fill never invents a CRS and grid assembly needs a warp.
- 2026-12-22: Parking Lot review: baseline smells, the ARD / ML patches item and the `OLCI_L1B` 404 bug leave this Parking Lot (stage 02 replaces the download smells; subsets are stage 03; cubes and the bug are tracked in `stac-architecture`).
