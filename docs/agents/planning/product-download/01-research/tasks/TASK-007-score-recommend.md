# TASK-007: Score candidates and write the recommendation

## 1. Goal

`RESEARCH.md` §6 gives the user one comparison and one recommendation (keep local, wrap a library behind a pystac API, or migrate), with trade-offs, so they can decide what stage 02 builds.

## 2. Context & References

- **Plan section:** DESIGN.md step 7.
- **Upstream tasks:** TASK-002, TASK-004, TASK-005, TASK-006, TASK-009, TASK-010, TASK-011
    - TASK-002: §2 desk scores (M1-M5, nice-to-haves, S1-S5, V1-V4) and the format inventory per row.
    - TASK-004: §3 download spike results per tool × row × granularity × transfer.
    - TASK-005: §4 streaming results per format.
    - TASK-006: §5 server-side results per service.
    - TASK-010: R6 (Landsat C2 L1) download results on CDSE in §3.3.
    - TASK-011: R6 download results from USGS M2M in §3.3 and §3.5 (M2M script per band and bundle, eodag `usgs` bundle).
    - TASK-009: §8 consumer map and, per option (keep and extend baseline, wrap stac-asset, wrap eodag), I1 consumer impact, I2 adoption changes, I3 build-in-house cost per missing feature, I4 ownership after, as counted-line ranges.
- **Key files:** `01-research/RESEARCH.md`, `PLAN.md` (Constraints, Stage Contracts 01 → 02).
- **Relevant skills:** `geospatial`, `software-dev`.
- **Constraints the recommendation must respect (PLAN.md):** raw files on disk are the primary product; the API stays a pystac wrapper; every source needs an HTTPS path; local hardware and HPC targets (HPC untested in this stage).

## 3. Subtasks

- [x] 1. Build one comparison table per track (download, streaming, server-side) from §2-§5, updating desk scores with spike evidence.
- [x] 2. Answer per-asset vs whole-product: what each provider offers and what each tool handles.
- [x] 3. State where streaming fits (per format) and where server-side services fit.
- [x] 4. Write the recommendation with trade-offs (maintenance, coverage, migration cost from §8: adopt-vs-build counted-line ranges per option).
- [x] 5. List findings that need HPC confirmation (for the Parking Lot item).
- [x] 6. Evaluate a two-path design: (A) full product download, (B) subset by time, bbox and bands written as native-grid raw files with the same sidecar format. For each source and format, state which paths are feasible and at what cost (§3, §4, §5), and whether stage 02 should offer both.

## 4. Requirements & Constraints

- **Technical:** Every score traces back to a §2-§5 entry.
- **Business:** One recommended option; alternatives listed with why they lost. No implementation.
- **Out of scope:** The stage 02 contract (TASK-008).

## 5. Acceptance Criteria

- [x] AC-1: §6 has a comparison table per track where every cell references its §2-§5 evidence.
- [x] AC-2: §6 names exactly one recommended option with at least one trade-off accepted and one rejected alternative.
- [x] AC-3: §6 answers the granularity question per provider.
- [x] AC-4: §6 lists findings needing HPC confirmation.
- [x] AC-5: §6 has a source × path feasibility table (path A, path B) with evidence per cell and a recommendation on offering both paths.
- [ ] AC-5: Pre-commit passes; no em dashes.

## 6. Testing & Validation

```bash
F=docs/agents/planning/product-download/01-research/RESEARCH.md
uv run pre-commit run --files "$F"   # expect: Passed
grep -c $'\u2014' "$F"                # expect: 0
```

## 7. Completion Protocol

1. Verify every AC in Section 5; run Section 6.
2. Check off subtasks and ACs; note deviations below.
3. Summarize, propose the commit, and wait for approval:
    ```bash
    git add docs/agents/planning/product-download/01-research/RESEARCH.md docs/agents/planning/product-download/01-research/tasks/TASK-007-score-recommend.md
    git commit -m "docs(research): score candidates and recommend download approach (closes TASK-007)"
    ```

**Deviations:**

- Option A is recommended in a pystac-native form (items in, local items with sidecars out), not as "extend `StacSearch` and `Asset`" as §8 framed it, because `stac-architecture` retires `Asset`. §8 estimates still apply to the transfer features. Accepted by the user 2026-12-22.
- Added §6.4 table per provider and §6.5 two-path table (subtask 6, AC-5); path B backends (odc-stac / GDAL, Sentinel Hub, Earth Engine) are kept out of the A/B/C choice.
- Fixed a stale §3.5 line that still said no Landsat L1 raw-file source was known.
