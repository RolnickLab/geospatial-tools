# TASK-001: Document the baseline download implementation

## 1. Goal

`RESEARCH.md` §1 describes how the current code downloads STAC search results for each provider, what it does well and what it lacks, scored on the same criteria as every candidate.

## 2. Context & References

- **Plan section:** DESIGN.md step 1, "Document baseline: current download flow, per-provider behavior, gaps".
- **Upstream tasks:** none
- **Key files:**
    - `src/geospatial_tools/stac/core.py`: `create_planetary_computer_catalog` (line 49, PC signing via `modifier=sign_inplace`), `create_copernicus_catalog` (78), `create_usgs_landsat_catalog` (107), `download_stac_asset` (418), `StacSearch._download_assets` (761), `_download_results` (825), `download_search_results` (853), `AbstractStacWrapper.download` (1038), `Asset.merge_asset` / `reproject_merged_asset` (285, 328).
    - `src/geospatial_tools/stac/utils.py`: S3 client setup (~60), `download_url_s3` (125).
    - `src/geospatial_tools/utils.py`: `download_url` (180).
    - `src/geospatial_tools/stac/copernicus/auth.py`: `get_copernicus_token` (64).
    - `src/geospatial_tools/stac/usgs_landsat/auth.py`: `build_usgs_session` (132).
- **Relevant skills:** `geospatial`, `software-dev`.
- **Criteria to score (from DESIGN.md):**
    - Must-haves: M1 raw files on disk in the provider's format; M2 pystac at the boundary; M3 HTTPS path for every in-scope source; M4 installs with `uv`, no daemon, no pin conflicts; M5 non-interactive auth for PC, CDSE, USGS or Earthdata.
    - Nice-to-haves: retries and resume; concurrency; checksum verification; idempotent skip of existing files; local STAC item sidecar; per-asset and whole-product granularity; cost of adding a source; maintenance; license.
- **RESEARCH.md layout** (created here, filled by later tasks): §1 Baseline, §2 Desk review, §3 Download spikes, §4 Streaming spikes, §5 Server-side spikes, §6 Scoring and recommendation, §7 Draft stage 02 contract.

## 3. Subtasks

- [x] 1. Create `01-research/RESEARCH.md` with the §1-§7 headers and a one-line purpose under each.
- [x] 2. Trace the download flow from `AbstractStacWrapper.download` to the file on disk; write it as a text tree.
- [x] 3. Write a per-provider summary (PC, CDSE, USGS): catalog URL, auth, transfer protocol, granularity, file naming, failure behavior.
- [x] 4. List gaps, each with `file:line` evidence (e.g. no retries, no resume, sequential only, no checksum, S3-only CDSE path, USGS blocked, failures return `None` silently).
- [x] 5. Score the baseline on M1-M5 and the nice-to-haves, with `file:line` evidence per cell.

## 4. Requirements & Constraints

- **Technical:** Evidence is `file:line` in the current branch; no claims from memory.
- **Business:** Describe, do not fix. Design smells found go to a "Smells" list at the end of §1 for the user to triage.
- **Out of scope:** Any `src/` change; candidate tools (TASK-002).

## 5. Acceptance Criteria

- [x] AC-1: `RESEARCH.md` exists with §1-§7 headers.
- [x] AC-2: §1 contains the flow tree, a per-provider summary for PC, CDSE and USGS, and a gaps list where every item cites `file:line`.
- [x] AC-3: §1 scores the baseline on M1-M5 and every nice-to-have as pass / partial / fail, each with evidence.
- [x] AC-4: No em dash characters in the file.
- [x] AC-5: Pre-commit hooks pass on the file.

## 6. Testing & Validation

```bash
F=docs/agents/planning/product-download/01-research/RESEARCH.md
uv run pre-commit run --files "$F"          # expect: all hooks Passed
grep -c $'\u2014' "$F"                       # expect: 0
grep -c '^## ' "$F"                          # expect: 7 (or more if subsections use ##)
```

## 7. Completion Protocol

1. Verify every AC in Section 5.
2. Run all Section 6 commands.
3. Check off subtasks and ACs here; note deviations below.
4. Summarize, propose the commit, and wait for approval:
    ```bash
    git add docs/agents/planning/product-download/01-research/RESEARCH.md docs/agents/planning/product-download/01-research/tasks/TASK-001-document-baseline.md
    git commit -m "docs(research): document baseline download implementation (closes TASK-001)"
    ```

**Deviations:** §1 adds a "Smells" subsection (1.5) as Section 4 requires. Line citations verified against commit `44b5cad`.
