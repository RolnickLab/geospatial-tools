# DESIGN: Stage 01, download options research

Research protocol for stage 01 of [PLAN.md](../PLAN.md). Output is `01-research/RESEARCH.md` plus committed spike scripts. No `src/` changes. No SPEC; steps are split into `01-research/tasks/`.

## 1. 🎯 Scope & Context

Downloads today go through `StacSearch._download_assets` → `download_stac_asset` (`src/geospatial_tools/stac/core.py:418,761`), with one branch per provider: PC SAS signing over HTTPS, CDSE OAuth token + boto3 S3 (`stac/utils.py:125`), USGS session (blocked on M2M credentials). Collections wired today: PC S1/S2/S3, CDSE S2, USGS Landsat C2 L1. This stage finds out whether an external tool does this better for raw files on disk, across those sources and levels, on local hardware and HPC. Network access: DRAC Fir compute nodes have internet; other DRAC clusters download on login nodes only; Mila downloads run in jobs only. S3 egress from HPC is untested, so every source needs an HTTPS path. All spikes in this stage run locally; HPC validation is in the PLAN.md Parking Lot. Formats are whatever each provider serves for a given level; the research records them and does not exclude any. Second question: where streaming access (range reads of only the needed bands and window) beats whole-file download.

## 2. 🧠 Architectural Approach (Trade-offs & Strategy)

```diff
 docs/agents/planning/product-download/
   PLAN.md
+  01-research/
+    DESIGN.md      # this protocol
+    RESEARCH.md    # findings, scores, recommendation, draft contract
+    tasks/         # one file per step below
+    spikes/        # throwaway scripts, committed, never imported by src/
+      README.md    # how-to per spike, for manual review
+      common.py    # shared spike rows (catalog, collection, AOI, dates) and output checks
```

**Strategy: desk review, then gated spikes, then decision.** Desk review covers every candidate; download spikes run on a shortlist that passes the must-haves, plus the server-side services and streaming readers, which have their own criteria. Rejected: spiking every download tool (too costly for tools that fail a must-have on paper); desk review only (cannot prove auth behavior or real outputs).

**Candidates**

- Baseline: current local implementation.
- STAC asset download: stac-asset.
- Multi-source search + download (could replace our STAC layer): eodag, rslearn / OlmoEarth (Ai2), earthaccess (NASA Earthdata), cdsetool (CDSE).
- Streaming access (second access mode):
    - Windowed reads through GDAL `/vsicurl/` with rasterio / rioxarray, optionally writing the subset to a local COG ("subset-to-disk").
    - Lazy array loaders: odc-stac (tested as a reader only; the ARD product stays in the Parking Lot); stackstac desk-only.
    - Non-COG formats: VirtualiZarr / kerchunk for NetCDF (S3 OLCI), GDAL on JP2 inside SAFE (CDSE).
- Server-side processing (tested for comparison, not the primary path): openEO (CDSE), Sentinel Hub (CDSE), Earth Engine.

**Download criteria.** Each scored pass / partial / fail with evidence (doc URL, version, or spike output). No weighted totals.

- Must-haves (fail any → off the shortlist):
    - M1 Raw files on disk in the provider's format.
    - M2 pystac at the boundary, or a thin adapter from `pystac.Item`.
    - M3 HTTPS download path for every in-scope source.
    - M4 Installs with `uv` in our env, no daemon or container; no conflict with numpy 2.4 / xarray / dask pins.
    - M5 Non-interactive auth for PC, CDSE and USGS or Earthdata (env vars or files).
- Nice-to-haves: retries and resume; concurrency; checksum verification; idempotent skip of existing files; local STAC item sidecar with hrefs rewritten to local paths (promoted to Frozen stage 02 contract requirement on 2026-12-22 for `stac-architecture` stage 04 `odc.stac.load()`; completed TASK-002/004 scores unchanged, factored into TASK-007/008); per-asset and whole-product granularity; cost of adding a new source; maintenance (release cadence, maintainers); license.

**Streaming criteria.** Scored per source format, since the format decides most of it.

- S1 Format supports efficient range reads (COG, Zarr) or not (JP2 in SAFE, zipped products, NetCDF without a virtual index).
- S2 Where it can run: tested locally only. HPC is documented, not tested: Fir and Mila compute jobs have internet; other DRAC compute nodes do not, so streaming is not possible there.
- S3 Auth survives long reads: PC SAS tokens expire, so lazy graphs need re-signing; same question for CDSE OAuth tokens.
- S4 Bytes and time for one AOI subset vs full-asset download.
- S5 Subset-to-disk keeps provenance: written file plus sidecar STAC item pointing at the source.

**Server-side criteria.** M1 does not apply (outputs are processed by design).

- V1 Output fidelity vs the raw product: values, CRS, resolution, nodata, processing baseline.
- V2 Quotas, cost and account setup (CDSE monthly quotas, Earth Engine Cloud project and license terms).
- V3 Auth works non-interactively (env vars or files, no browser flow).
- V4 Reproducibility: can the same request be rerun later and get the same output.

**Integration criteria** (adopt vs build, approved 2026-12-21). Scored per option: keep and extend the baseline, wrap stac-asset, wrap eodag.

- I1 Consumer impact: for each consumer of downloaded products (`Asset` / `AssetSubItem`, `merge_asset`, `reproject_merged_asset`, `download_and_process_sentinel2_asset`, `scripts/sentinel_2_search_and_process/`, the 3 notebooks and their notebook tests, unit tests), whether it keeps working, needs adapting, or breaks (file layout and naming, return types, whole-product folders).
- I2 Adoption changes: files and functions changed in `src/`, tests and notebooks to rewrite, new dependencies, workarounds we would own (e.g. stac-asset atomic writes); estimated counted lines and PRs.
- I3 Build in-house: per missing feature (parallel downloads, retries, resume, atomic writes, size or checksum check, sidecar item, CDSE HTTPS alternates, whole-product download, token refresh), estimated counted lines, tests needed and risk.
- I4 Ownership after the change: provider auth code, workarounds and upgrade exposure we keep maintaining.

Estimates are counted-line ranges (PLAN.md PR sizing), not hours.

**Spike matrix.** Rows pick one source × processing level each; 3 items per row.

| Row | Source     | Collection / level                                               | Auth                 | Transfers                            |
| --- | ---------- | ---------------------------------------------------------------- | -------------------- | ------------------------------------ |
| R1  | PC         | `sentinel-2-l2a` (L2A)                                           | SAS signing          | HTTPS                                |
| R2  | PC         | `sentinel-1-grd` (GRD)                                           | SAS signing          | HTTPS                                |
| R3  | PC         | `landsat-c2-l2` (L2, not wired in our code yet)                  | SAS signing          | HTTPS                                |
| R4  | CDSE       | `sentinel-2-l1c` (L1C)                                           | OAuth                | HTTPS, S3                            |
| R5  | CDSE       | `sentinel-2-l2a` (L2A)                                           | OAuth                | HTTPS, S3                            |
| R6  | CDSE, USGS | `landsat-c2-l1-oli-tirs` (L1); USGS M2M `landsat_ot_c2_l1`       | OIDC / S3; M2M token | HTTPS, S3 (step 10); HTTPS (step 11) |
| R7  | PC         | `sentinel-3-olci-wfr-l2-netcdf` (OLCI L2 WFR; PC has no OLCI L1) | SAS signing          | HTTPS                                |
| R8  | CDSE       | `sentinel-3-olci-1-efr-ntc` (OLCI L1 EFR)                        | OAuth                | HTTPS, S3                            |

- All spikes run locally.
- Download spikes: shortlist × all rows. Where a provider offers both, test per-asset download (individual bands / files) and whole-product download (SAFE, SEN3, zip) separately.
- Streaming spikes: R1 (PC COG, best case) and R5 (CDSE JP2, likely worst case), one AOI, 3 items.
- Server-side spikes: S2 L2A over the same AOI and 3 dates.
- Per cell, record: granularity (asset or product), success or failure with the verbatim error, auth setup steps, wall time and size, output layout and format, whether a sidecar item is written, and behavior on interrupt and rerun.

**Spike conventions** (shared by every spike task).

- One script per candidate and mode in `spikes/`, e.g. `baseline_download.py`, `stac_asset_download.py`, `streaming_windowed.py`.
- Rows (catalog URL, collection, AOI bbox, date range, asset keys) live once in `spikes/common.py` so every tool fetches the same items; `common.py` also holds the output check (file opens with rasterio / xarray, or is a valid archive / product folder, and is not HTML). Justified as a shared module: every spike script uses it.
- CLI: `--row R1 --out data/spikes/<tool>` plus `--granularity asset|product` where relevant. `data/` is gitignored.
- Run from the repo root with the project env plus the candidate, which also tests M4: `uv run --with <package> python docs/agents/planning/product-download/01-research/spikes/<script>.py --row R1 --out data/spikes/<tool>`.
- Credentials come from `.env` (existing names: `COPERNICUS_USERNAME`, `COPERNICUS_PASSWORD`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `COPERNICUS_S3_ENDPOINT`; new ones documented in the README).
- Results print to stdout as one Markdown table row per item, ready to paste into RESEARCH.md.
- `spikes/README.md` has one section per spike: purpose, prerequisites (accounts, env vars, disk space), exact command, expected output, cleanup.
- Spikes are exploratory: no pytest tests (TDD exemption); they must pass the project's pre-commit hooks.

**Accepted trade-offs.** 3 items per row gives a first idea of variance, not throughput at scale; scaled-up tests come later on fewer candidates. Desk claims carry a version and date.

## 3. 🛡️ Verification & Failure Modes (FMEA)

**Test strategy**

- Tracer bullet (first spike): baseline downloads R1 (3 PC S2 L2A items, one band) locally, then stac-asset downloads the same items. Proves the spike harness and the recording format before anything else.
- Every spike cell in RESEARCH.md has the exact command, script path in `spikes/`, tool version and outcome; a cell without these counts as not run.
- Every spike has a README how-to that a reviewer can follow from a clean checkout.
- Every desk claim cites a source URL and version; claims without one are marked "unverified".
- Output check per downloaded file: opens with `rasterio` / `xarray` (or is a valid zip / SAFE / SEN3 for whole products) and is not an HTML error page (known USGS failure mode).

**Known risks**

- Credentials: USGS M2M download access granted 2026-12-22 (R6, step 11). CDSE account needed for R4, R5, R8 and the CDSE server-side services; Earth Engine needs a registered Cloud project. Confirm all before spikes.
- Secrets: tokens or signed URLs must not land in RESEARCH.md, spike scripts or spike output; scripts read credentials from env vars and redact query strings from logged hrefs.
- CDSE rate limits, concurrent-session caps and quotas can fail spikes for reasons unrelated to the tool; record and retry once.
- Local-only evidence: a tool that works locally may still fail on HPC (no S3 egress, login-node CPU limits, proxy rules). Recommendation must say which findings need HPC confirmation.
- Sentinel-3 products are large (OLCI L1 EFR about 140 MB zipped per product, more per item when downloading all assets); check local disk space before R7/R8.
- Staleness: library facts drift; every claim carries a date (2026-12).
- Scope creep: odc-stac tested as a reader only, not as an ARD pipeline.
- Network variance: record location, time and bytes; do not generalize 3 items to throughput claims.

## 4. 📋 Granular Implementation Steps

Each step becomes one task file in `tasks/`. Steps 9 to 11 were added later: step 9 runs after step 4 and before step 7; step 10 runs after step 4 and before step 5; step 11 runs after step 10 and before step 6 (task order follows the **Upstream tasks** lines).

1. ✅ **Document baseline**: RESEARCH.md §1, current download flow, per-provider behavior, gaps (no retries, resume, concurrency, checksum; S3-only CDSE path; USGS blocked).
2. ✅ **Desk-review candidates**: RESEARCH.md §2, one section per candidate scored on its criteria, with version, license, last release, sources. Also: the format each provider serves per row, the CDSE S3 OLCI collection id, and any alternative source for Landsat C2 L1. Ends with a proposed download shortlist of at most 3 including baseline. **STOP for shortlist approval.**
3. ✅ **Run tracer bullet**: create `spikes/common.py` and `spikes/README.md`; run R1 with baseline and the first shortlisted tool; fix the recording format in RESEARCH.md §3.
4. ✅ **Run local download spikes**: remaining rows × shortlist, per-asset and whole-product where offered, each with a README how-to.
5. ✅ **Run streaming spikes**: R1 and R5, windowed read and subset-to-disk, each with a README how-to; record S1-S5 in RESEARCH.md §4.
6. ✅ **Run server-side spikes**: openEO, Sentinel Hub, Earth Engine on the same AOI, each with a README how-to; record V1-V4 in RESEARCH.md §5.
7. ✅ **Score and recommend**: RESEARCH.md §6, comparison table including the §8 adopt-vs-build estimates, recommendation (keep local, wrap a library behind a pystac API, or migrate) with trade-offs, answer to the per-asset vs whole-product question, where streaming and server-side services fit, and which findings need HPC confirmation.
8. ✅ **Draft stage 02 contract**: RESEARCH.md §7, inputs, on-disk layout and naming, sidecar metadata, error behavior, auth configuration. **STOP for user decision**; record it in PLAN.md §9 and close the stage.
9. ✅ **Map consumers and estimate adopt vs build**: RESEARCH.md §8, I1-I4 per option, using §1 and the verified tool behavior from §3. Feeds step 7.
10. ✅ **Run R6 on CDSE**: Landsat C2 L1 from CDSE `landsat-c2-l1-oli-tirs` with the three download tools, results in RESEARCH.md §3.3; answers the PLAN.md §8 open question. Feeds step 7.
11. ✅ **Run R6 on USGS M2M**: Landsat C2 L1 per band and as bundles from USGS M2M, with a new spike script and eodag's `usgs` provider, results in RESEARCH.md §3.3; answers the USGS M2M open question in PLAN.md §8. Feeds steps 6 and 7.

## 5. ⏭️ Next Step

Approved 2026-12-18. Tasks in `tasks/`.
