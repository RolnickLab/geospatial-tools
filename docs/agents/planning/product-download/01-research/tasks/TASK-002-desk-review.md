# TASK-002: Desk-review candidates and propose a shortlist

## 1. Goal

`RESEARCH.md` §2 scores every candidate on paper, inventories what each provider serves per spike row, and proposes a download shortlist of at most 3 tools (baseline included) for the user to approve.

## 2. Context & References

- **Plan section:** DESIGN.md step 2. Ends with **STOP for shortlist approval**.
- **Upstream tasks:** TASK-001
    - TASK-001 provides `RESEARCH.md` with §1-§7 headers and the baseline scored on M1-M5 and nice-to-haves (pass / partial / fail with evidence). Use the same scoring format here.
- **Key files:** `01-research/RESEARCH.md`, `01-research/DESIGN.md` (criteria, rows), `src/geospatial_tools/stac/core.py:38-40` (catalog URLs: PC `https://planetarycomputer.microsoft.com/api/stac/v1`, CDSE `https://stac.dataspace.copernicus.eu/v1/`, USGS `https://landsatlook.usgs.gov/stac-server`).
- **Relevant skills:** `geospatial`.
- **Candidates:**
    - Download: stac-asset, eodag, rslearn / OlmoEarth (Ai2), earthaccess, cdsetool.
    - Streaming: GDAL `/vsicurl/` via rasterio / rioxarray, odc-stac, stackstac, VirtualiZarr / kerchunk (NetCDF).
    - Server-side: openEO (CDSE), Sentinel Hub (CDSE), Earth Engine.
- **Criteria:**
    - Download must-haves: M1 raw files on disk in the provider's format; M2 pystac at the boundary or a thin adapter from `pystac.Item`; M3 HTTPS path for every in-scope source; M4 installs with `uv`, no daemon or container, no conflict with numpy 2.4 / xarray / dask pins; M5 non-interactive auth for PC, CDSE, USGS or Earthdata.
    - Download nice-to-haves: retries and resume; concurrency; checksum; idempotent skip; local STAC item sidecar with local hrefs; per-asset and whole-product granularity; cost of adding a source; maintenance; license.
    - Streaming (per format): S1 range-read support; S2 where it can run; S3 auth survives long reads; S4 bytes and time vs full download; S5 subset keeps provenance.
    - Server-side: V1 output fidelity; V2 quotas, cost, account setup; V3 non-interactive auth; V4 reproducibility.
- **Spike rows:**
    - R1 PC `sentinel-2-l2a`; R2 PC `sentinel-1-grd`; R3 PC `landsat-c2-l2`; R4 CDSE `sentinel-2-l1c`; R5 CDSE `sentinel-2-l2a`; R6 USGS `landsat-c2l1` (desk only unless another source is found); R7 PC `sentinel-3-olci-l1b-efr` (found invalid, replaced by `sentinel-3-olci-wfr-l2-netcdf`); R8 CDSE Sentinel-3 OLCI L1 EFR (found: `sentinel-3-olci-1-efr-ntc`).

## 3. Subtasks

- [x] 1. Write one subsection per candidate: what it is, version and date checked, license, last release, maintainers, source URLs, scores on its criteria set.
- [x] 2. Verify every row's collection exists by querying the catalog; record the verbatim collection id and source URL.
- [x] 3. Find the CDSE Sentinel-3 OLCI L1 EFR collection id (R8).
- [x] 4. Inventory per row: asset formats, whether whole products are offered (SAFE, SEN3, zip) and how, typical item size.
- [x] 5. Search for an alternative Landsat C2 L1 source (R6); record what was searched and the result.
- [x] 6. List the credentials and accounts each later spike needs, with the env var names to use.
- [x] 7. Propose a shortlist of at most 3 download tools including baseline, with one-line reasons; note which tool goes first in TASK-003 (tracer bullet).

## 4. Requirements & Constraints

- **Technical:** Every claim cites a URL and a version; otherwise mark it "unverified". Dates are 2026-12.
- **Business:** A tool failing any must-have on paper is off the download shortlist (it may still appear in streaming or server-side tracks).
- **Out of scope:** Running any download (TASK-003 onward); installing candidates beyond what is needed to read docs or check M4 resolution.

## 5. Acceptance Criteria

- [x] AC-1: Every candidate listed in Section 2 has a subsection with version, date checked, license and at least one source URL.
- [x] AC-2: Every score cell has evidence or reads "unverified".
- [x] AC-3: R1-R8 each have a verified collection id (or, for R6, the search result) and a format / granularity inventory.
- [x] AC-4: A credentials checklist exists for every spike task (TASK-003 to TASK-006).
- [x] AC-5: The shortlist has at most 3 entries, includes baseline, and names the tracer-bullet tool.
- [x] AC-6: No em dashes; pre-commit passes on `RESEARCH.md`.

## 6. Testing & Validation

```bash
# Collection checks (expect HTTP 200 and the id echoed back)
for c in sentinel-2-l2a sentinel-1-grd landsat-c2-l2 sentinel-3-olci-l1b-efr; do
  curl -s "https://planetarycomputer.microsoft.com/api/stac/v1/collections/$c" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])'
done
curl -s "https://stac.dataspace.copernicus.eu/v1/collections" | python3 -c 'import json,sys; [print(c["id"]) for c in json.load(sys.stdin)["collections"]]'

# M4 resolution check for a candidate (expect: resolves, no downgrade of numpy / xarray / dask)
uv run --with <package> python -c 'import numpy, xarray, dask; print(numpy.__version__, xarray.__version__, dask.__version__)'

F=docs/agents/planning/product-download/01-research/RESEARCH.md
uv run pre-commit run --files "$F"   # expect: Passed
grep -c $'\u2014' "$F"                # expect: 0
```

## 7. Completion Protocol

1. Verify every AC in Section 5; run Section 6.
2. Check off subtasks and ACs; note deviations below.
3. **STOP:** present the shortlist and ask the user to approve it before TASK-003.
4. Propose the commit and wait for approval:
    ```bash
    git add docs/agents/planning/product-download/01-research/RESEARCH.md docs/agents/planning/product-download/01-research/tasks/TASK-002-desk-review.md
    git commit -m "docs(research): desk review of download candidates and shortlist (closes TASK-002)"
    ```

**Deviations:**

- R7 changed: PC has no `sentinel-3-olci-l1b-efr` (HTTP 404); R7 is now `sentinel-3-olci-wfr-l2-netcdf`. DESIGN.md and TASK-004 updated.
- Tool docs were read through a web-fetch agent; claims it could not confirm are marked "unverified" in RESEARCH.md.
- stackstac desk-only in TASK-005 (decided 2026-12-21); DESIGN.md and TASK-005 updated.
