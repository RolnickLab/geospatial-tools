# Download spikes: how to run them

Throwaway scripts for the stage 01 research ([DESIGN.md](../DESIGN.md), results in [RESEARCH.md](../RESEARCH.md)). They are never imported by `src/`.

## Setup

- Run every command from the repo root, with the project environment (`uv sync` done once).
- Candidate tools are not project dependencies: `uv run --with <package>` adds them for one run.
- Downloads go under `data/spikes/` (gitignored). Delete it when done: `rm -rf data/spikes`.
- Spike rows (catalog, collection, area, dates, assets) are defined once in `common.py`, in `ROWS`. Every tool downloads the same 3 items per row.
- Each script prints a Markdown table, one row per item, ready to paste into RESEARCH.md §3. Rerun behavior and the command are added by hand.
- `result` is `ok` only if every file passes `check_output` (in `common.py`): rasters must open and their last pixel must be readable, which catches truncated downloads.

## Baseline (project code)

Downloads each item with the project's `StacSearch.download_search_results`.

- Prerequisites: none for Planetary Computer rows (R1, R2, R3, R7). CDSE rows need the credentials listed in RESEARCH.md §2.5, set in the environment (tested in TASK-004).

- Command:

    ```bash
    GEO_LOG_LEVEL=WARNING uv run python docs/agents/planning/product-download/01-research/spikes/baseline_download.py --row R1 --out data/spikes/baseline
    ```

- Expected output: 3 table rows with `ok`, 2 `.tif` files per item, about 430 MB per item for R1.

- Files land flat in `--out`, named `<item id>_<asset key>.tif`.

- `GEO_LOG_LEVEL=WARNING` hides the project's INFO logs, which go to stdout and would mix with the table. The script strips URL query strings (SAS signatures) from those logs either way.

## stac-asset

Downloads each item with `stac_asset.blocking.download_item`, keeping only the row's assets.

- Prerequisites: none for Planetary Computer rows (signing is built in).

- Command:

    ```bash
    uv run --with stac-asset python docs/agents/planning/product-download/01-research/spikes/stac_asset_download.py --row R1 --out data/spikes/stac-asset
    ```

- Expected output: 3 table rows with `ok` and `sidecar` `yes (<item id>.json)`.

- Files land in `--out/<item id>/` with their original file names, next to the item JSON whose asset hrefs point to the local files.

## Try it yourself

- Another row: change `--row` (R1 to R8, see `ROWS`).
- Rerun the same command: both tools skip files that already exist.
- Interrupt a download (Ctrl+C after a few seconds), list the output folder, then rerun. See RESEARCH.md §3.2 for what each tool leaves behind.
