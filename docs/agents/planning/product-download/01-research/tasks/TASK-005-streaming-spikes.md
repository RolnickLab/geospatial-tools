# TASK-005: Run streaming spikes (windowed and lazy reads)

## 1. Goal

`RESEARCH.md` §4 shows, for a PC COG row and a CDSE JP2 row, whether reading only the needed bands and window works, what it costs against a full download, and whether a subset written to disk keeps its provenance.

## 2. Context & References

- **Plan section:** DESIGN.md step 5.
- **Upstream tasks:** TASK-003
    - TASK-003 provides `spikes/common.py` (`ROWS`, `STREAM_AOI`, `search_items`, `check_output`, signatures below), `spikes/README.md` with the setup section, and the recording table in `RESEARCH.md` §3.
- **Key files:** `01-research/RESEARCH.md` (§2 streaming desk scores, §3 full-download sizes and times for R1 / R5 if TASK-004 ran), `spikes/`.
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
- **Streaming criteria (per format):** S1 range-read support; S2 where it can run (tested locally; HPC documented: Fir and Mila compute jobs have internet, other DRAC compute nodes do not); S3 auth survives long reads (PC SAS tokens expire; CDSE OAuth tokens too); S4 bytes and time for one AOI subset vs full-asset download; S5 subset-to-disk keeps provenance (file plus sidecar STAC item pointing at the source).
- **Rows:** R1 PC `sentinel-2-l2a` (COG, best case), R5 CDSE `sentinel-2-l2a` (JP2 in SAFE, likely worst case). AOI: `STREAM_AOI`, 3 items.

## 3. Subtasks

- [x] 1. Create `spikes/streaming_windowed.py`: rasterio / rioxarray windowed read over `/vsicurl/` (or the provider's HTTPS path) for 2 bands; optional `--write-cog` writes the subset plus a sidecar STAC item JSON referencing the source item.
- [x] 2. Create `spikes/streaming_lazy.py`: load the same items with odc-stac, compute the AOI subset (stackstac is desk-only, see `RESEARCH.md` §2.3). Also record whether CDSE S2 items carry complete `proj:*` and `raster:bands` (`nodata`, `dtype`) metadata needed by `odc.stac.load()` (cross-plan input for `stac-architecture` stages 03 and 04).
- [x] 3. Measure wall time and network bytes (e.g. `psutil.net_io_counters` delta, approximate) and compare with the full-asset size from a HEAD request or §3.
- [x] 4. Test token expiry handling on paper (docs) and, if cheap, by reusing an expired PC signature; record the result.
- [x] 5. Record desk notes for non-COG formats: NetCDF (R7 / R8) with VirtualiZarr / kerchunk, JP2 in SAFE.
- [x] 6. Fill `RESEARCH.md` §4 (S1-S5 per format) and add README how-tos.

## 4. Requirements & Constraints

- **Technical:** Local only. Same 3 items as `search_items` returns for R1 and R5.
- **Business:** Subset output is not the raw product; it is recorded as a second access mode only.
- **Out of scope:** Building an ARD pipeline; HPC runs.

## 5. Acceptance Criteria

- [x] AC-1: Both scripts run on R1 and R5 and print one Markdown row per item (result, wall time, bytes, full-asset size).
- [x] AC-2: `--write-cog` output passes `check_output` and has a sidecar STAC item whose links point to the source item.
- [x] AC-3: §4 scores S1-S5 for COG (R1), JP2 in SAFE (R5) and NetCDF (desk), each with evidence.
- [x] AC-4: README how-tos for both scripts.
- [x] AC-5: Pre-commit passes; no secrets; no em dashes.

## 6. Testing & Validation

```bash
S=docs/agents/planning/product-download/01-research/spikes
uv run --with psutil python $S/streaming_windowed.py --row R1 --out data/spikes/streaming --write-cog
uv run --with psutil python $S/streaming_windowed.py --row R5 --out data/spikes/streaming --write-cog
uv run --with odc-stac --with psutil python $S/streaming_lazy.py --row R1 --out data/spikes/streaming
# expect: 3 Markdown rows per run, result ok or a verbatim error
uv run pre-commit run --files $S/*.py $S/README.md docs/agents/planning/product-download/01-research/RESEARCH.md   # expect: Passed
```

## 7. Completion Protocol

1. Verify every AC in Section 5; run Section 6.
2. Check off subtasks and ACs; note deviations below.
3. Summarize, propose the commit, and wait for approval:
    ```bash
    git add docs/agents/planning/product-download/01-research/spikes docs/agents/planning/product-download/01-research/RESEARCH.md docs/agents/planning/product-download/01-research/tasks/TASK-005-streaming-spikes.md
    git commit -m "docs(research): streaming access spikes on PC COG and CDSE JP2 (closes TASK-005)"
    ```

**Deviations:**

- `STREAM_AOI` moved to (-73.68, 45.515, -73.63, 45.545): the old box was inside only the T18TXR item of each row, so 2 of 3 items would have read nothing. Not used by any earlier task.
- R5 run over both HTTPS and S3 (the task named HTTPS or the provider path); `streaming_lazy.py` takes `--transfer` too.
- Token expiry (subtask 4) on paper only: a real PC SAS expiry test needs a 45-minute wait.
- Subset sidecar extended beyond the task: `proj:*`, `nodata`, `data_type`, a `bands` list and declared extensions, so it meets the frozen stage 02 sidecar shape and reloads with `odc.stac.load()`; finding recorded in §4.3.
- Bytes are a machine-wide `psutil` delta; GDAL windowed times include two 1-byte size requests per item.
- `streaming_lazy.py` rows omit the full-asset size (AC-1): the same items and bands are sized by `streaming_windowed.py`.
