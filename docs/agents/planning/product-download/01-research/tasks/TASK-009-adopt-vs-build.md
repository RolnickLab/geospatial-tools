# TASK-009: Map product consumers and estimate adopt vs build

## 1. Goal

`RESEARCH.md` §8 lists everything in the repo that uses downloaded products and, for each option (keep and extend the baseline, wrap stac-asset, wrap eodag), estimates the repo changes needed to adopt it against the work to build the missing features in-house, so TASK-007 can compare options on cost as well as capability.

## 2. Context & References

- **Plan section:** DESIGN.md step 9 and "Integration criteria" (I1-I4). Runs after TASK-004, before TASK-007.
- **Upstream tasks:** TASK-001, TASK-004
    - TASK-001 provides `RESEARCH.md` §1: download flow (`AbstractStacWrapper.download` → `StacSearch._download_assets` → `download_stac_asset`), per-provider behavior, gaps (no retries, resume, concurrency, checksum, sidecar; S3-only CDSE path; unused CDSE token; split error contract) and smells parked in PLAN.md.
    - TASK-004 provides `RESEARCH.md` §3: verified behavior of baseline, stac-asset and eodag per row (granularity, transfer, layout on disk, sidecar, rerun and interrupt behavior). TASK-003 already showed stac-asset leaves truncated files at final paths when interrupted and skips them on rerun.
- **Key files (consumers found 2026-12-21, recheck):**
    - `src/geospatial_tools/stac/core.py`: `Asset`, `AssetSubItem`, `merge_asset`, `reproject_merged_asset`, `StacSearch.download_*`, `AbstractStacWrapper.download`.
    - `src/geospatial_tools/stac/planetary_computer/sentinel_1.py`, `sentinel_2.py` (incl. `download_and_process_sentinel2_asset`), `sentinel_3.py`; `src/geospatial_tools/stac/usgs_landsat/landsat.py`.
    - `scripts/sentinel_2_search_and_process/download_and_process.py`.
    - `notebooks/copernicus_sentinel2_exploration.ipynb`, `planetary_computer_sentinel2_exploration.ipynb`, `stac_api_tools.ipynb`, and their copies under `tests/test_notebooks/`.
    - `tests/test_copernicus.py`, `tests/test_planetary_computer_sentinel1.py`, `tests/test_planetary_computer_sentinel3.py`.
- **Relevant skills:** `software-dev`, `geospatial`.
- **Integration criteria (DESIGN.md):**
    - I1 Consumer impact: keeps working, needs adapting, or breaks.
    - I2 Adoption changes: `src/` files and functions, tests and notebooks, new dependencies, workarounds we would own; counted lines and PRs.
    - I3 Build in-house: per missing feature, counted lines, tests, risk.
    - I4 Ownership after the change.

## 3. Subtasks

- [x] 1. Recheck the consumer list with `grep`; for each consumer, record what it relies on (return types, file naming, flat layout, per-band GeoTIFFs).
- [x] 2. For each option, mark each consumer I1 (works / adapt / breaks) with the reason.
- [x] 3. Estimate I2 per option: files and functions touched, tests and notebooks to change, new dependencies, workarounds (e.g. atomic-write wrapper for stac-asset, `from_pystac` adapter for eodag); counted-line range and PR count.
- [x] 4. Estimate I3 for the baseline: one line per missing feature (parallel downloads, retries, resume, atomic writes, size or checksum check, sidecar item, CDSE HTTPS alternates, whole-product download, token refresh) with counted-line range, tests needed and risk.
- [x] 5. Write I4 per option and a summary table of the three options.

## 4. Requirements & Constraints

- **Technical:** Estimates are counted-line ranges per the PLAN.md PR sizing rules, with the reasoning in one line each. Cite `file:line` for every consumer dependency.
- **Business:** Respect PLAN.md §3: raw files on disk, pystac at the boundary, HTTPS path for every source. Public API may change.
- **Out of scope:** Choosing the option (TASK-007); writing any `src/` change.

## 5. Acceptance Criteria

- [x] AC-1: §8 lists every consumer found by the Section 6 `grep`, each with what it relies on and a `file:line`.
- [x] AC-2: §8 has I1 per consumer per option, and I2 and I4 per option.
- [x] AC-3: §8 has an I3 line for every missing feature listed in Subtask 4, each with a counted-line range, tests and risk.
- [x] AC-4: §8 ends with a summary table comparing the three options on I1-I4.
- [x] AC-5: Pre-commit passes; no em dashes.

## 6. Testing & Validation

```bash
grep -rlnE "merge_asset|reproject_merged_asset|downloaded_assets|download_search_results|download_and_process_sentinel2_asset|download_best_cloud_cover|download_sorted_by_cloud|\.download\(|AssetSubItem|Asset\(" \
  --include=*.py --include=*.ipynb src scripts tests notebooks   # expect: every file listed in §8
F=docs/agents/planning/product-download/01-research/RESEARCH.md
uv run pre-commit run --files "$F"   # expect: Passed
grep -c $'\u2014' "$F"                # expect: 0
```

## 7. Completion Protocol

1. Verify every AC in Section 5; run Section 6.
2. Check off subtasks and ACs; note deviations below.
3. Summarize, propose the commit, and wait for approval:
    ```bash
    git add docs/agents/planning/product-download/01-research/RESEARCH.md docs/agents/planning/product-download/01-research/DESIGN.md docs/agents/planning/product-download/01-research/tasks/TASK-009-adopt-vs-build.md
    git commit -m "docs(research): map product consumers and estimate adopt vs build (closes TASK-009)"
    ```

**Deviations:**

- Added `tests/test_s3_utils.py` to the consumer list: the `grep` does not match it, but it breaks if the S3 helpers are deleted.
- Line numbers are at commit `7ddfefc`: main changed `stac/core.py` since TASK-001, so they differ from §1, which cites `44b5cad`.
- Dependency counts re-resolved with Python 3.13: main now requires `>=3.13` (TASK-002 resolved with 3.12).
