# TASK-004: Run local download spikes across all rows

## 1. Goal

Every shortlisted tool is tried on every spike row locally, per-asset and whole-product where offered, HTTPS and S3 for CDSE, with results in `RESEARCH.md` §3 and a how-to per script in `spikes/README.md`.

## 2. Context & References

- **Plan section:** DESIGN.md step 4.
- **Upstream tasks:** TASK-003
    - TASK-003 provides `spikes/common.py` (`ROWS`, `STREAM_AOI`, `search_items`, `check_output`, signatures below), `spikes/README.md` with the setup section, and the recording table in `RESEARCH.md` §3.
- **Key files:** `01-research/RESEARCH.md` (§2 shortlist, format inventory, credentials checklist), `spikes/`.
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
- **Rows:** R1 PC `sentinel-2-l2a`; R2 PC `sentinel-1-grd`; R3 PC `landsat-c2-l2`; R4 CDSE `sentinel-2-l1c` (HTTPS, S3); R5 CDSE `sentinel-2-l2a` (HTTPS, S3); R6 USGS `landsat-c2l1` (only if TASK-002 found a usable source, else skip with a note); R7 PC `sentinel-3-olci-wfr-l2-netcdf` (PC has no OLCI L1); R8 CDSE `sentinel-3-olci-1-efr-ntc` (HTTPS, S3).

## 3. Subtasks

- [ ] 1. Create `spikes/<tool>_download.py` for each remaining shortlisted tool.
- [ ] 2. Check free disk space before R7 / R8 (Sentinel-3 products are hundreds of MB to GB each).
- [ ] 3. Run every tool × row, per-asset and whole-product where the provider offers both; CDSE rows over HTTPS and S3 separately.
- [ ] 4. For each cell, rerun once and interrupt once to record rerun and resume behavior.
- [ ] 5. Fill `RESEARCH.md` §3; mark cells a tool cannot do as "not supported" with evidence and cells a provider does not offer as "not offered".
- [ ] 6. Add a how-to per new script to `spikes/README.md`.

## 4. Requirements & Constraints

- **Technical:** Same 3 items per row for every tool (`search_items`). Local machine only.
- **Business:** A CDSE failure from rate limits or session caps is retried once and recorded as such, not as a tool failure.
- **Out of scope:** Streaming (TASK-005), server-side services (TASK-006), HPC, scoring (TASK-007).

## 5. Acceptance Criteria

- [ ] AC-1: Every tool × row × granularity × transfer cell in §3 is filled: ok with details, verbatim error, "not supported" or "not offered".
- [ ] AC-2: Every downloaded file passes `check_output`, or the cell records why not.
- [ ] AC-3: Every script has a README how-to with prerequisites, command, expected output and cleanup.
- [ ] AC-4: No token or signed query string in outputs, `RESEARCH.md` or README.
- [ ] AC-5: Pre-commit passes on `spikes/` and `RESEARCH.md`; no em dashes.

## 6. Testing & Validation

```bash
S=docs/agents/planning/product-download/01-research/spikes
df -h data/                                                   # expect: enough space for R7 / R8
for r in R1 R2 R3 R4 R5 R7 R8; do
  uv run --with <package> python $S/<tool>_download.py --row $r --out data/spikes/<tool> --granularity asset
done                                                          # expect: 3 Markdown rows per run
uv run pre-commit run --files $S/*.py $S/README.md docs/agents/planning/product-download/01-research/RESEARCH.md   # expect: Passed
grep -rnE 'sig=|se=20' $S docs/agents/planning/product-download/01-research/RESEARCH.md   # expect: no output
```

## 7. Completion Protocol

1. Verify every AC in Section 5; run Section 6.
2. Check off subtasks and ACs; note deviations below.
3. Summarize, propose the commit, and wait for approval:
    ```bash
    git add docs/agents/planning/product-download/01-research/spikes docs/agents/planning/product-download/01-research/RESEARCH.md docs/agents/planning/product-download/01-research/tasks/TASK-004-local-download-spikes.md
    git commit -m "docs(research): local download spikes across all rows (closes TASK-004)"
    ```

**Deviations:** none yet.
