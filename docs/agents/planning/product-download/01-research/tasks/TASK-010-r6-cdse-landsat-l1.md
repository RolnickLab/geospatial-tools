# TASK-010: Run R6 (Landsat C2 L1) on CDSE

## 1. Goal

R6 moves from USGS (desk only) to CDSE `landsat-c2-l1-oli-tirs`, and baseline, stac-asset and eodag are run on it like R4, R5 and R8, so `RESEARCH.md` §3 answers whether Landsat 8/9 Level-1 downloads over HTTPS and S3 (PLAN.md §8 open question, which blocks `stac-architecture` stage 05).

## 2. Context & References

- **Plan section:** DESIGN.md step 10. Runs before TASK-005.
- **Upstream tasks:** TASK-004
    - TASK-004 provides the three download scripts (`baseline_download.py`, `stac_asset_download.py`, `eodag_download.py`), `common.py` (`ROWS`, `Row`, `search_items`, `check_output`), `run_matrix.sh`, and the CDSE results and findings in `RESEARCH.md` §3.3-3.5.
- **Key files:** `01-research/spikes/common.py` (`ROWS["R6"]`), `eodag_download.py` (`EODAG_COLLECTIONS`, `EODAG_ASSET_PATTERNS`), `run_matrix.sh`, `spikes/README.md`, `RESEARCH.md` §2.1 and §3.3-3.5, `docs/agents/KNOWLEDGE.md`.
- **Relevant skills:** `geospatial`, `software-dev`.
- **Spike conventions:** as in TASK-004 (scripts in `spikes/`, Typer CLI `--row --out --granularity --transfer`, credentials from `.env`, one Markdown row per item, no tokens or signed query strings printed, README how-to, pre-commit passes).
- **Item facts (checked 2026-12-22, item `LC09_L1TP_014029_20240725_20240725_02_T1`):**
    - Collection starts 2014-12-14; 3 Landsat 8/9 L1TP items over `AOI_BBOX` in `SUMMER_2024`.
    - Band assets `B1`-`B11` (red `B4`, NIR `B5`), QA and angle bands: `s3://` hrefs with an `alternate.https` href, no `file:size`.
    - Whole product: `Product` asset, HTTPS zip (about 1.4 GB, `file:size` present), no S3 alternate.
    - `proj:*` and `raster:scale` / `raster:offset` per asset; no `raster:bands` (`nodata`, `dtype`).
- **Cost:** whole products are about 1.4 GB each; the full R6 cell set downloads about 15-20 GB and takes 1-2 hours.

## 3. Subtasks

- [x] 1. Point `ROWS["R6"]` at CDSE: `landsat-c2-l1-oli-tirs`, assets `B4`, `B5`, `product_asset="Product"`.
- [x] 2. Find eodag's collection id for Landsat C2 L1 on `cop_dataspace` / `cop_dataspace_s3` and its asset names; add R6 to `EODAG_COLLECTIONS` and `EODAG_ASSET_PATTERNS`. If eodag has none, record "not supported" with the evidence.
- [x] 3. Add R6 to the CDSE loop in `run_matrix.sh` and run the R6 cells (each twice: first run and rerun) into `spikes/results/2026-12-22-r6.txt`.
- [x] 4. Add R6 rows to `RESEARCH.md` §3.3; update §2.1 and §3.5 where R6 differs from R4 / R5 / R8; update KNOWLEDGE.md (CDSE Landsat L1 quirks).
- [x] 5. Answer the PLAN.md §8 open question and record it in Decisions & Learnings; update README (R6 no longer skipped).

## 4. Requirements & Constraints

- **Technical:** Local only; same 3 items as `search_items("R6")`. No interrupt tests: behavior depends on tool and transfer, already covered on R5 (§3.4).
- **Business:** USGS desk findings in §2 stay; R6 now means "Landsat C2 L1, best available source".
- **Out of scope:** USGS M2M; streaming on R6 (TASK-005 covers R1 and R5).

## 5. Acceptance Criteria

- [x] AC-1: Every R6 tool × granularity × transfer cell in §3.3 is filled: ok with details, verbatim error, "not supported" or "not offered", with first-run and rerun behavior.
- [x] AC-2: Every downloaded file passes `check_output`, or the cell records why not.
- [x] AC-3: PLAN.md §8 open question answered and closed, with the answer in Decisions & Learnings.
- [x] AC-4: No token or signed query string in outputs, `RESEARCH.md` or README.
- [x] AC-5: Pre-commit passes; no em dashes.

## 6. Testing & Validation

```bash
S=docs/agents/planning/product-download/01-research/spikes
GEO_LOG_LEVEL=WARNING uv run --env-file .env python $S/baseline_download.py --row R6 --out data/spikes/r6-baseline
uv run --with stac-asset --env-file .env python $S/stac_asset_download.py --row R6 --transfer https --out data/spikes/r6-stac-asset
uv run --with eodag --env-file .env python $S/eodag_download.py --row R6 --granularity product --transfer s3 --out data/spikes/r6-eodag
# expect: 3 Markdown rows per run, result ok or a verbatim error
grep -rnE 'sig=|se=20' $S docs/agents/planning/product-download/01-research/RESEARCH.md   # expect: no output
uv run pre-commit run --files $S/*.py $S/*.sh $S/README.md $S/results/* docs/agents/planning/product-download/01-research/RESEARCH.md docs/agents/KNOWLEDGE.md   # expect: Passed
```

## 7. Completion Protocol

1. Verify every AC in Section 5; run Section 6.
2. Check off subtasks and ACs; note deviations below.
3. Summarize, propose the commit, and wait for approval:
    ```bash
    git add docs/agents/planning/product-download docs/agents/KNOWLEDGE.md
    git commit -m "Run R6 Landsat C2 L1 download spikes on CDSE (closes TASK-010)"
    ```

**Deviations:**

- eodag has no Landsat collection on `cop_dataspace` / `cop_dataspace_s3`, so `eodag_download.py` falls back to `from_pystac` for rows without one; that path fails before any request. Recorded as "not supported".
- No file was downloaded (every cell failed on access), so AC-2 holds trivially: each cell records why.
- Root cause checked beyond the matrix: same token answers 206 on an S2 asset, OData shows the product online, CDSE pages state the download restriction.
- R6 cells ran from a scratch copy of `run_matrix.sh`'s `run()` (R6 only); `run_matrix.sh` now includes R6 in its CDSE loop.
- Harness fix: `result_row` joins multi-line errors onto one line (stac-asset's aiohttp errors split rows and dropped the time column in the R6 log, so §3.3 gives those times as "\<5").
