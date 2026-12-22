# TASK-011: Run R6 (Landsat C2 L1) from USGS M2M

## 1. Goal

Download the 3 R6 items from USGS through the M2M API, per band and as product bundles, with a new spike script and with eodag's `usgs` provider, so `RESEARCH.md` §3.3 shows whether USGS M2M is a usable raw-file Landsat 8/9 L1 source (PLAN.md §8 open question, which blocks `stac-architecture` stage 05).

## 2. Context & References

- **Plan section:** DESIGN.md step 11. Runs after TASK-010 and before TASK-006.
- **Upstream tasks:** TASK-010
    - TASK-010 provides `ROWS["R6"]` (CDSE `landsat-c2-l1-oli-tirs`, `search_items("R6")` returns the 3 items) and the CDSE R6 results in `RESEARCH.md` §3.3 (all blocked).
- **Key files:** `01-research/spikes/common.py` (`search_items`, `check_output`, `check_files`, `redact`, `result_row`, `RESULT_HEADER`), `src/geospatial_tools/stac/usgs_landsat/auth.py` (`build_usgs_session`), `spikes/README.md`, `RESEARCH.md` §2.1, §2.2 (eodag), §3.3, §3.5, `docs/agents/KNOWLEDGE.md` (USGS Landsat).
- **Relevant skills:** `geospatial`, `software-dev`.
- **Spike conventions:** as in TASK-004 (Typer CLI `--row --out --granularity`, credentials from `.env`, one Markdown row per item, no tokens or signed query strings printed, README how-to, pre-commit passes).
- **M2M flow (verified 2026-12-22, `LC08_L1TP_014028_20240701_20240711_02_T1`, see KNOWLEDGE.md):**
    - `login-token` with `USGS_USERNAME` / `USGS_TOKEN`; the account has `download` permission.
    - `scene-list-add` (`datasetName: landsat_ot_c2_l1`, `idField: displayId`), then `download-options` (`includeSecondaryFileGroups: true`): product bundle (about 1.2 GB) and per-band files under `secondaryDownloads` (`..._B4.TIF`, 88 MB).
    - `download-request` returns `availableDownloads[].url` (signed, `landsatlook.usgs.gov`, plain GET) or `preparingDownloads` (poll `download-retrieve`).
    - Landsat display ids are the CDSE R6 item ids, so items come from `search_items("R6")`.
- **eodag `usgs` provider:** uses the `usgs` package (0.3.7), whose `api.login(username, token)` calls `login-token`, so eodag's `password` credential takes the application token. It stores the API key in `~/.usgs`.
- **Cost:** bundles are about 1.2 GB each; the R6 USGS cells download about 8 GB (script bundles, eodag bundles, bands, reruns skip).

## 3. Subtasks

- [x] 1. Create `spikes/usgs_m2m_download.py`: `--granularity asset` downloads the row's bands (`B4`, `B5`) from `secondaryDownloads`, `product` downloads the bundle; rerun skips files whose size matches `download-options`; removes its scene list and logs out at the end.
- [x] 2. Teach `check_output` to validate `.tar` bundles (`tarfile.is_tarfile`).
- [x] 3. Run asset and product cells, each twice (first run and rerun), into `spikes/results/2026-12-22-r6-usgs.txt`.
- [x] 4. Run eodag's `usgs` provider on the same 3 items (whole product; per band if eodag offers it), first run and rerun; record its Landsat C2 L1 product type id. If it fails, record the verbatim error.
- [x] 5. Add the R6 USGS rows to `RESEARCH.md` §3.3 (baseline and stac-asset on paper: STAC hrefs redirect to the ERS login page); update §2.1, §2.2 (eodag USGS), §3.5; update KNOWLEDGE.md and the README how-to.
- [x] 6. Close the PLAN.md §8 open question and record the answer in Decisions & Learnings.

## 4. Requirements & Constraints

- **Technical:** Local only; HTTPS only (M2M offers no S3). No interrupt tests (covered on R5, §3.4). The script writes no sidecar: note in §3.5 what a sidecar would need (the anonymous USGS STAC item).
- **Business:** USGS M2M terms apply; stay with 3 items.
- **Out of scope:** Streaming on R6; bulk ordering (`download-order-*`); integrating M2M into `src/` (stage 02).

## 5. Acceptance Criteria

- [x] AC-1: Every R6 USGS cell in §3.3 (script asset, script product, eodag product, baseline and stac-asset on paper) is filled: ok with details, verbatim error, "not supported" or "not offered", with first-run and rerun behavior.
- [x] AC-2: Every downloaded file passes `check_output`, or the cell records why not.
- [x] AC-3: PLAN.md §8 open question answered and closed, with the answer in Decisions & Learnings.
- [x] AC-4: No token, API key or signed query string in outputs, `RESEARCH.md`, README or results.
- [x] AC-5: Pre-commit passes; no em dashes.

## 6. Testing & Validation

```bash
S=docs/agents/planning/product-download/01-research/spikes
uv run --env-file .env python $S/usgs_m2m_download.py --row R6 --granularity asset --out data/spikes/r6-usgs
uv run --env-file .env python $S/usgs_m2m_download.py --row R6 --granularity product --out data/spikes/r6-usgs
# expect: 3 Markdown rows per run, result ok; a rerun prints "skipped" sizes and takes seconds
grep -rnE 'sig=|se=20|token=|apiKey' $S docs/agents/planning/product-download/01-research/RESEARCH.md   # expect: no output
uv run pre-commit run --files $S/*.py $S/README.md $S/results/* docs/agents/planning/product-download/01-research/RESEARCH.md docs/agents/KNOWLEDGE.md   # expect: Passed
```

## 7. Completion Protocol

1. Verify every AC in Section 5; run Section 6.
2. Check off subtasks and ACs; note deviations below.
3. Summarize, propose the commit, and wait for approval:
    ```bash
    git add docs/agents/planning/product-download docs/agents/KNOWLEDGE.md
    git commit -m "Run R6 Landsat C2 L1 download spikes on USGS M2M (closes TASK-011)"
    ```

**Deviations:**

- M2M quirks found while running: `download-request` labels are capped at 50 characters (the script uses a hash of the file name), and `download-options` `filesize` under-reports bundles by 160-220 KB. The first product run flagged that mismatch on complete tars; the script now checks `Content-Length` and skips files that exist (atomic rename), the tars were deleted and the product cells rerun. The raw log keeps both runs.
- `eodag_download.py` gained `--provider usgs` (search by id on eodag's `usgs` provider) and the `EODAG__USGS__API__CREDENTIALS__*` mapping. eodag USGS asset granularity is not offered (bundle only, from its `UsgsApi.download` code), so only product cells ran.
- Found: each bundle holds the scene's USGS STAC JSON (remote hrefs, projection v1.0.0, no raster extension), recorded in §3.5 for the stage 02 sidecar contract.
- TASK-006 subtask 3 updated: R6 now has a raw reference (USGS band files).
