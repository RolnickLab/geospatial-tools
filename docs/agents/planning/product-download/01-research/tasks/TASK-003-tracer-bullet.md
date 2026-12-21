# TASK-003: Run the tracer-bullet spike (R1, baseline vs first shortlisted tool)

## 1. Goal

Baseline and the first shortlisted tool each download the same 3 PC Sentinel-2 L2A items locally, results are recorded in `RESEARCH.md` §3 in the fixed format, and a reviewer can rerun both from `spikes/README.md`.

## 2. Context & References

- **Plan section:** DESIGN.md step 3, "create `spikes/common.py` and `spikes/README.md`; run R1 with baseline and the first shortlisted tool; fix the recording format".
- **Upstream tasks:** TASK-002
    - TASK-002 provides the approved shortlist (at most 3 tools incl. baseline, tracer-bullet tool named), verified collection ids for R1-R8, per-row format inventory, and the credentials checklist in `RESEARCH.md` §2.
- **Key files:** `01-research/RESEARCH.md`, `src/geospatial_tools/stac/core.py` (`StacSearch`, `download_search_results` at 853, PC catalog at 38 / 49).
- **Relevant skills:** `geospatial`, `software-dev`.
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
- **R1:** PC `https://planetarycomputer.microsoft.com/api/stac/v1`, collection `sentinel-2-l2a`, SAS signing via `planetary_computer.sign_inplace`, HTTPS, COG per band.

## 3. Subtasks

- [x] 1. Create `spikes/common.py` with `ROWS` (all R1-R8 from TASK-002), `STREAM_AOI`, `search_items`, `check_output`.
- [x] 2. Create `spikes/baseline_download.py`: downloads the R1 items through the project's public API; confirms the item ids match `search_items("R1")`.
- [x] 3. Create `spikes/<tool>_download.py` for the tracer-bullet tool, same items.
- [x] 4. Run both on R1 (2 bands, e.g. B04 and B08, plus whole product if offered); run each twice to record rerun behavior; interrupt one run to record resume behavior.
- [x] 5. Write the recording table in `RESEARCH.md` §3 and fill the R1 rows.
- [x] 6. Write `spikes/README.md` with a setup section and how-tos for both scripts.

## 4. Requirements & Constraints

- **Technical:** Python 3 project env plus the candidate via `uv run --with`; no change to `pyproject.toml`.
- **Business:** Same 3 items for every tool. Outputs under `data/spikes/` only.
- **Out of scope:** Other rows (TASK-004), streaming (TASK-005).

## 5. Acceptance Criteria

- [x] AC-1: Both scripts download the 3 R1 items to `data/spikes/<tool>/` and `check_output` returns `"ok"` for every file.
- [x] AC-2: `RESEARCH.md` §3 has the recording table with every column filled for R1 for both tools, including rerun and interrupt behavior.
- [x] AC-3: `spikes/README.md` has setup plus one how-to per script; each command is copy-pastable from the repo root.
- [x] AC-4: No token or signed query string in stdout, `RESEARCH.md` or README (see the `grep` check in Section 6).
- [x] AC-5: Pre-commit passes on `spikes/` and `RESEARCH.md`; no em dashes.

## 6. Testing & Validation

```bash
S=docs/agents/planning/product-download/01-research/spikes
uv run python $S/baseline_download.py --row R1 --out data/spikes/baseline           # expect: 3 Markdown rows, result ok
uv run --with <package> python $S/<tool>_download.py --row R1 --out data/spikes/<tool>  # expect: 3 Markdown rows, result ok
uv run pre-commit run --files $S/*.py $S/README.md docs/agents/planning/product-download/01-research/RESEARCH.md   # expect: Passed
grep -rnE 'sig=|se=20' $S docs/agents/planning/product-download/01-research/RESEARCH.md   # expect: no output
```

## 7. Completion Protocol

1. Verify every AC in Section 5; run Section 6.
2. Check off subtasks and ACs; note deviations below.
3. Summarize, propose the commit, and wait for approval:
    ```bash
    git add docs/agents/planning/product-download/01-research/spikes docs/agents/planning/product-download/01-research/RESEARCH.md docs/agents/planning/product-download/01-research/tasks/TASK-003-tracer-bullet.md
    git commit -m "docs(research): tracer-bullet download spike on PC Sentinel-2 L2A (closes TASK-003)"
    ```

**Deviations:**

- `search_items` searches 10x more candidates in one page and keeps items that carry all the row's assets: early Sentinel-1 items over the AOI are HH/HV, and CDSE answered paging with HTTP 429.
- `check_output` reads the bottom-right pixel of rasters: header-only opening passed truncated stac-asset files as `ok`.
- R7 and R8 use the full July 2024 window (3 days gave 1 PC item); R8 asset keys are `Oa08_radianceData`, `Oa17_radianceData`.
- The baseline spike strips URL query strings from project log records: the project logs SAS-signed hrefs at INFO on stdout.
- Whole-product download not run on R1: PC does not offer it.
