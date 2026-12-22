# TASK-008: Draft the stage 02 download contract and close stage 01

## 1. Goal

`RESEARCH.md` §7 holds a draft contract for the recommended option that stage 02 can design against, and the user's decision is recorded in `PLAN.md`.

## 2. Context & References

- **Plan section:** DESIGN.md step 8. Ends with **STOP for user decision**.
- **Upstream tasks:** TASK-007
    - TASK-007 provides §6: the recommended option, granularity answer per provider, where streaming and server-side fit, and findings needing HPC confirmation.
- **Key files:** `01-research/RESEARCH.md`, `PLAN.md` (§6 Stage Contracts 01 → 02, §7 Parking Lot, §9 Decisions & Learnings).
- **Relevant skills:** `software-dev`, `geospatial`.
- **PLAN.md contract 01 → 02:**
    - Frozen: raw files on disk as the product; pystac at the API boundary; an HTTPS path for every source; local sidecar `pystac.Item` JSONs with asset hrefs rewritten to local paths, original STAC asset keys preserved, and `proj:*` / `raster:bands` metadata intact (downstream contract for `stac-architecture` stage 04 `odc.stac.load()`).
    - Open: exact public API shape, on-disk directory layout and naming (including sidecar filename and whether remote hrefs stay in `alternate`), which sources and levels ship first.

## 3. Subtasks

- [x] 1. Draft inputs: `pystac.Item` / `ItemCollection`, asset keys, granularity (asset or product), output directory.
- [x] 2. Draft outputs: on-disk layout and naming, sidecar STAC item with local hrefs, return type.
- [x] 3. Draft error behavior: per-asset failure, partial product, auth failure, rerun and resume.
- [x] 4. Draft auth configuration per provider (env var names, token refresh).
- [x] 5. Propose which sources and levels ship first in stage 02.
- [x] 6. **STOP**: present the recommendation and contract; ask the user to decide.
- [x] 7. After the decision: record it in `PLAN.md` §9, set stage 01 to `done`, check delivered outputs against the 01 → 02 contract, review the Parking Lot with the user.

## 4. Requirements & Constraints

- **Technical:** Contract is signatures and data shapes only, no implementation.
- **Business:** Must respect the frozen parts of the 01 → 02 contract; any change goes through the user first.
- **Out of scope:** Stage 02 DESIGN.

## 5. Acceptance Criteria

- [x] AC-1: §7 covers inputs, outputs, error behavior, auth configuration and first sources / levels.
- [x] AC-2: §7 does not contradict the frozen parts of the PLAN.md 01 → 02 contract.
- [x] AC-3: `PLAN.md` §9 records the user's decision with the date; stage 01 status is `done`.
- [x] AC-4: Pre-commit passes on `RESEARCH.md` and `PLAN.md`; no em dashes.

## 6. Testing & Validation

```bash
P=docs/agents/planning/product-download
uv run pre-commit run --files $P/01-research/RESEARCH.md $P/PLAN.md   # expect: Passed
grep -c $'\u2014' $P/01-research/RESEARCH.md $P/PLAN.md                # expect: 0 for each
grep -n '| 01 ' $P/PLAN.md                                            # expect: status done
```

## 7. Completion Protocol

1. Verify every AC in Section 5; run Section 6.
2. Check off subtasks and ACs; note deviations below.
3. Summarize, propose the commit, and wait for approval:
    ```bash
    git add docs/agents/planning/product-download/PLAN.md docs/agents/planning/product-download/01-research/RESEARCH.md docs/agents/planning/product-download/01-research/tasks/TASK-008-draft-contract.md
    git commit -m "docs(research): draft stage 02 download contract and close research stage (closes TASK-008)"
    ```

**Deviations:**

- The contract was settled through six rounds of questions with the user instead of one draft-then-decide step; every answer is in `PLAN.md` §9 and RESEARCH.md §7.
- Scope grew with the user's answers: path B became stage 03, CDSE S1 joined the first sources, so a quick CDSE S1 GRD check (R9, stac-asset only) ran before the contract froze (RESEARCH.md §3.3).
- Cross-plan: plans stay separate with a shared stage order in both PLANs; the `stac-architecture` PLAN was edited in its worktree (uncommitted, for its branch): Landsat L1 from USGS M2M, canonical band StrEnums, pydantic job config parked there.
- Parking Lot review done with the user: baseline smells, the ARD item and the `OLCI_L1B` bug removed; HTTP Range resume and a non-STAC coordinator added.
