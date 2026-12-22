# TASK-006: Run server-side service spikes (openEO, Sentinel Hub, Earth Engine)

## 1. Goal

`RESEARCH.md` §5 shows what each server-side service returns for the same AOI and dates, how it compares with the raw product, and what accounts, quotas and auth it needs.

## 2. Context & References

- **Plan section:** DESIGN.md step 6.
- **Upstream tasks:** TASK-003, TASK-005, TASK-011
    - TASK-003 provides `spikes/common.py` (`ROWS`, `STREAM_AOI`, `search_items`, `check_output`), README setup, and the recording table.
    - TASK-005 provides subset-to-disk COGs of R1 and R5 over `STREAM_AOI` in `data/spikes/streaming/`, used as the raw reference for V1.
- **Key files:** `01-research/RESEARCH.md` (§2 server-side desk scores and credentials checklist), `spikes/`.
- **Relevant skills:** `geospatial`.
- **Spike conventions (shared contract, from DESIGN.md):**
    - Scripts live in `01-research/spikes/`, one per candidate and mode; never imported by `src/`.
    - `spikes/common.py` (created in TASK-003) holds `ROWS` (per row: catalog URL, collection id, AOI bbox, date range, asset keys), `STREAM_AOI` (small bbox for streaming and server-side spikes), `search_items(row: str, max_items: int = 3) -> list[pystac.Item]` (deterministic: sorted by datetime) and `check_output(path: Path) -> str` (`"ok"` if the file opens with rasterio / xarray or is a valid archive / product folder and is not HTML, else the reason).
    - CLI: `--row R1 --out data/spikes/<tool>`, plus `--granularity asset|product` where relevant. `data/` is gitignored.
    - Run from the repo root: `uv run --with <package> python docs/agents/planning/product-download/01-research/spikes/<script>.py --row R1 --out data/spikes/<tool>`.
    - Credentials from `.env`; existing names: `COPERNICUS_USERNAME`, `COPERNICUS_PASSWORD`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `COPERNICUS_S3_ENDPOINT`. New names go in the README. Never print tokens or signed URL query strings.
    - Results print to stdout as one Markdown table row per item, ready to paste into `RESEARCH.md`.
    - `spikes/README.md`: one section per spike with purpose, prerequisites (accounts, env vars, disk space), exact command, expected output, cleanup.
    - Exploratory: no pytest tests; must pass pre-commit hooks.
- **Recording format (fixed in TASK-003, `RESEARCH.md` §3):** one table per row with columns: tool, version, granularity, transfer, item id, result (ok / verbatim error), wall time, size, output layout and format, sidecar written, rerun behavior, command.
- **Server-side criteria:** V1 output fidelity vs the raw product (values, CRS, resolution, nodata, processing baseline); V2 quotas, cost, account setup; V3 non-interactive auth (env vars or files, no browser flow); V4 reproducibility (same request later, same output).
- **Services:** openEO via CDSE, Sentinel Hub Process API via CDSE, Earth Engine (needs a registered Google Cloud project; non-interactive auth via service account). Requests: Sentinel-2 L2A, 2 bands, `STREAM_AOI`, the 3 dates of R5; and R6 Landsat 8/9 Collection 2 L1, bands red and NIR (`B4`, `B5`), `STREAM_AOI`, the 3 dates of R6 (added 2026-12-22: CDSE blocks Landsat L1 downloads for general accounts, so these services are the only open CDSE route, TASK-010). Earth Engine also serves Landsat C2 L1 (`LANDSAT/LC08/C02/T1`).

## 3. Subtasks

- [x] 1. Confirm accounts and credentials for each service; if one is missing, record "not run: no credentials" and ask the user before continuing.
- [x] 2. Create `spikes/server_openeo.py`, `spikes/server_sentinelhub.py`, `spikes/server_earthengine.py`, each writing GeoTIFFs to `data/spikes/<service>/`.
- [x] 3. Compare each output with the TASK-005 raw subset: CRS, resolution, nodata, per-band value difference statistics. R6: compare with the USGS M2M band files (TASK-011, `data/spikes/r6-usgs/<item id>/<item id>_B4.TIF`, `_B5.TIF`) windowed to `STREAM_AOI`.
- [x] 4. Record quota usage per request and account setup steps.
- [x] 5. Fill `RESEARCH.md` §5 (V1-V4 per service) and add README how-tos.

## 4. Requirements & Constraints

- **Technical:** Local only. Credentials from `.env`; new env var names documented in the README.
- **Business:** Stay within free tiers; stop and ask before anything that could incur cost.
- **Out of scope:** Using these services as the primary path; HPC runs.

## 5. Acceptance Criteria

- [x] AC-1: Each service either produces outputs for the 3 dates of R5 and of R6 that pass `check_output`, or §5 records the verbatim reason it did not run.
- [x] AC-2: §5 has V1-V4 for each service with evidence, including value comparison against the raw subset.
- [x] AC-3: README how-to per script, including account setup and env vars.
- [x] AC-4: Pre-commit passes; no secrets; no em dashes.

## 6. Testing & Validation

```bash
S=docs/agents/planning/product-download/01-research/spikes
uv run --with openeo --env-file .env python $S/server_openeo.py --row R5 --out data/spikes/openeo
uv run --env-file .env python $S/server_sentinelhub.py --row R5 --out data/spikes/sentinelhub
uv run --with earthengine-api --env-file .env python $S/server_earthengine.py --row R5 --project <cloud project> --out data/spikes/earthengine
# repeat the three commands with --row R6
# expect: 3 Markdown rows per run, result ok or a verbatim error
uv run pre-commit run --files $S/*.py $S/README.md docs/agents/planning/product-download/01-research/RESEARCH.md   # expect: Passed
```

## 7. Completion Protocol

1. Verify every AC in Section 5; run Section 6.
2. Check off subtasks and ACs; note deviations below.
3. Summarize, propose the commit, and wait for approval:
    ```bash
    git add docs/agents/planning/product-download/01-research/spikes docs/agents/planning/product-download/01-research/RESEARCH.md docs/agents/planning/product-download/01-research/tasks/TASK-006-server-side-spikes.md
    git commit -m "docs(research): server-side service spikes (closes TASK-006)"
    ```

**Deviations:**

- Sentinel Hub is called through its REST Process API with `requests`, not the `sentinelhub` package: the service, not its SDK, is under test, and the project already depends on `requests`.
- Auth: Sentinel Hub and openEO accept a `cdse-public` password-grant token (`COPERNICUS_USERNAME` / `COPERNICUS_PASSWORD`) as well as the dashboard OAuth client (`SCI_HUB_CLIENT_ID` / `SCI_HUB_CLIENT_SECRET`, `--auth client`); both were run. Earth Engine runs on Application Default Credentials (gcloud) with project `bow-valley-inference`: the old `~/.config/earthengine/credentials` was rejected; a service account was not tested.
- Each request asks for the raw reference's exact grid, so V1 compares pixel by pixel instead of on CRS, resolution and statistics only. Shared code is in `spikes/server_common.py`; `read_window` moved from `streaming_windowed.py` to `common.py` so the server scripts can reuse it.
- R6 for openEO: not offered (no Landsat Level-1 collection on CDSE). R6 for Sentinel Hub: TOA reflectance only, compared with the USGS DN converted through the bundle's MTL coefficients.
- Quota: Sentinel Hub reports processing units per request (`x-processingunits-spent`); openEO sync requests and Earth Engine report no cost.
- The first client secret in `.env` was wrong (secrets are shown only once, at creation); the user created a new client. Quirk in KNOWLEDGE.md.
