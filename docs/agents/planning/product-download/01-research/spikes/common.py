"""
Shared spike rows, item search and output checks for the product download research.

Throwaway research code: never imported by `src/`. See the README in this folder.
"""

import re
import tarfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pystac
import pystac_client
import rasterio
from rasterio.warp import transform_bounds
from rasterio.windows import Window, from_bounds

PC_STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
CDSE_STAC_URL = "https://stac.dataspace.copernicus.eu/v1"
USGS_STAC_URL = "https://landsatlook.usgs.gov/stac-server"

# Montreal area: small enough for quick searches, covered by every collection below.
AOI_BBOX = (-73.75, 45.45, -73.45, 45.65)
# About 4 x 3 km inside AOI_BBOX and inside every R1 / R5 item footprint (T18TWR and T18TXR overlap), for windowed
# and server-side requests.
STREAM_AOI = (-73.68, 45.515, -73.63, 45.545)
SUMMER_2024 = "2024-07-01/2024-07-31"
AOI_CRS = "EPSG:4326"

DEFAULT_MAX_ITEMS = 3
# Some items lack a requested asset (e.g. Sentinel-1 HH/HV scenes), so search wider and filter.
CANDIDATE_FACTOR = 10
SNIFF_BYTES = 512
BYTES_PER_MB = 1_000_000
RASTER_SUFFIXES = {".tif", ".tiff", ".jp2"}
NETCDF_SIGNATURES = (b"\x89HDF", b"CDF")
# Products ship HTML / XSL index pages; HTML anywhere else means an error or login page was saved.
HTML_SUFFIXES = {".html", ".htm", ".xsl"}
ZIP_SIGNATURE = b"PK\x03\x04"
QUERY_STRING = re.compile(r"\?[^\s'\"]*")


@dataclass(frozen=True)
class Row:
    """One spike row: a source and processing level, searched the same way by every tool."""

    catalog_url: str
    collection: str
    bbox: tuple[float, float, float, float]
    datetime: str
    assets: tuple[str, ...]
    # Asset holding the whole product (zip), when the catalog offers one.
    product_asset: str | None = None


ROWS: dict[str, Row] = {
    "R1": Row(PC_STAC_URL, "sentinel-2-l2a", AOI_BBOX, SUMMER_2024, ("B04", "B08")),
    "R2": Row(PC_STAC_URL, "sentinel-1-grd", AOI_BBOX, SUMMER_2024, ("vv", "vh")),
    "R3": Row(PC_STAC_URL, "landsat-c2-l2", AOI_BBOX, SUMMER_2024, ("red", "nir08")),
    "R4": Row(CDSE_STAC_URL, "sentinel-2-l1c", AOI_BBOX, SUMMER_2024, ("B04", "B08"), product_asset="Product"),
    "R5": Row(CDSE_STAC_URL, "sentinel-2-l2a", AOI_BBOX, SUMMER_2024, ("B04_10m", "B08_10m"), product_asset="Product"),
    # CDSE serves Landsat L1 downloads to Copernicus Services only: general accounts get HTTP 403 / S3 AccessDenied.
    "R6": Row(CDSE_STAC_URL, "landsat-c2-l1-oli-tirs", AOI_BBOX, SUMMER_2024, ("B4", "B5"), product_asset="Product"),
    "R7": Row(PC_STAC_URL, "sentinel-3-olci-wfr-l2-netcdf", AOI_BBOX, SUMMER_2024, ("chl-nn", "iwv")),
    "R8": Row(
        CDSE_STAC_URL,
        "sentinel-3-olci-1-efr-ntc",
        AOI_BBOX,
        SUMMER_2024,
        ("Oa08_radianceData", "Oa17_radianceData"),
        product_asset="product",
    ),
    # CDSE serves S1 GRD as COGs (item ids end in _COG); some scenes are HH/HV only, filtered out by search_items.
    "R9": Row(CDSE_STAC_URL, "sentinel-1-grd", AOI_BBOX, SUMMER_2024, ("vv", "vh"), product_asset="Product"),
}

RESULT_HEADER = (
    "| tool | version | granularity | transfer | item id | result | wall time (s) | size (MB) | files | sidecar |\n"
    "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"
)


class NotOfferedError(ValueError):
    """The catalog does not offer the requested granularity for this row."""


def assets_for(row: str, granularity: str) -> list[str]:
    """
    Asset keys to download for a row: its band assets, or its whole-product asset.

    Raises:
        NotOfferedError: If `granularity` is "product" and the catalog has no product asset.
    """
    spec = ROWS[row]
    if granularity == "asset":
        return list(spec.assets)
    if spec.product_asset is None:
        raise NotOfferedError(f"{row}: no whole-product asset in {spec.catalog_url}")
    return [spec.product_asset]


def files_under(path: Path) -> list[Path]:
    """The file itself, or every file inside a downloaded product folder."""
    if path.is_dir():
        files = sorted(child for child in path.rglob("*") if child.is_file())
        return files
    return [path]


def search_items(row: str, max_items: int = DEFAULT_MAX_ITEMS) -> list[pystac.Item]:
    """
    Return the first `max_items` items of a spike row that carry all its assets, oldest first.

    Items are not signed, so every tool starts from the same catalog metadata.

    Args:
        row: Key in `ROWS`, e.g. "R1".
        max_items: Number of items to return.

    Returns:
        Items sorted by datetime, then id.
    """
    spec = ROWS[row]
    client = pystac_client.Client.open(spec.catalog_url)
    # One page for all candidates: CDSE rate-limits paging (HTTP 429 seen 2026-12-21).
    candidate_count = max_items * CANDIDATE_FACTOR
    search = client.search(
        collections=[spec.collection],
        bbox=spec.bbox,
        datetime=spec.datetime,
        sortby=[{"field": "properties.datetime", "direction": "asc"}],
        max_items=candidate_count,
        limit=candidate_count,
    )
    candidates = sorted(search.items(), key=lambda item: (item.datetime, item.id))
    items = [item for item in candidates if all(asset in item.assets for asset in spec.assets)]
    first_items = items[:max_items]
    return first_items


def check_output(path: Path) -> str:  # noqa: PLR0911  # one guard clause per format reads clearer than nesting
    """
    Check that a downloaded file or product folder looks like real data.

    Args:
        path: Downloaded file, or extracted product folder.

    Returns:
        "ok", or the reason the output is not usable.
    """
    if not path.exists():
        return "missing"
    if path.is_dir():
        has_files = any(child.is_file() for child in path.rglob("*"))
        if has_files:
            return "ok"
        return "empty folder"

    with path.open("rb") as file:
        head = file.read(SNIFF_BYTES)
    if not head:
        return "empty file"
    suffix = path.suffix.lower()
    lowered = head.lower()
    is_html = b"<html" in lowered or b"<!doctype html" in lowered
    if is_html and suffix not in HTML_SUFFIXES:
        return "html page instead of data"

    if suffix in RASTER_SUFFIXES:
        return _check_raster(path)
    # Some tools save CDSE product zips without a suffix (named after the URL path, "$value").
    if suffix == ".zip" or head.startswith(ZIP_SIGNATURE):
        if zipfile.is_zipfile(path):
            return "ok"
        return "invalid zip"
    # USGS M2M product bundles. Reads the first header only: callers compare sizes to catch truncation.
    if suffix == ".tar":
        if tarfile.is_tarfile(path):
            return "ok"
        return "invalid tar"
    if suffix == ".nc":
        if head.startswith(NETCDF_SIGNATURES):
            return "ok"
        return "not a NetCDF / HDF5 file"
    # Metadata, previews and auxiliary files inside products: non-empty and not an error page is enough.
    return "ok"


def _check_raster(path: Path) -> str:
    # Opening only reads the header, so a truncated download still opens. Reading the
    # bottom-right pixel touches the last full-resolution tile, at the end of a COG.
    try:
        with rasterio.open(path) as dataset:
            last_pixel = Window(col_off=dataset.width - 1, row_off=dataset.height - 1, width=1, height=1)
            dataset.read(1, window=last_pixel)
    except rasterio.errors.RasterioError as error:
        return f"unreadable raster (truncated?): {error}"
    return "ok"


def check_files(files: list[Path], expected_count: int) -> str:
    """
    Check every downloaded file and the file count.

    Returns:
        "ok", or the problems found, joined with "; ".
    """
    problems = []
    for path in files:
        status = check_output(path)
        if status != "ok":
            problems.append(f"{path.name}: {status}")
    if len(files) < expected_count:
        problems.append(f"{len(files)} of {expected_count} assets downloaded")
    if problems:
        result = "; ".join(problems)
        return result
    return "ok"


def read_window(href: str, aoi: tuple[float, float, float, float]) -> tuple[np.ndarray, dict]:
    """Read the AOI window of band 1 and return it with a GeoTIFF profile for that window."""
    with rasterio.open(href) as dataset:
        bounds = transform_bounds(AOI_CRS, dataset.crs, *aoi)
        full = Window(col_off=0, row_off=0, width=dataset.width, height=dataset.height)
        aoi_window = from_bounds(*bounds, transform=dataset.transform)
        pixel_window = aoi_window.round_offsets().round_lengths()
        window = pixel_window.intersection(full)
        data = dataset.read(1, window=window)
        profile = {
            "crs": dataset.crs,
            "transform": dataset.window_transform(window),
            "width": window.width,
            "height": window.height,
            "dtype": data.dtype,
            "nodata": dataset.nodata,
        }
    return data, profile


def redact(text: str) -> str:
    """Replace URL query strings (SAS signatures, tokens) in a message before printing it."""
    redacted = QUERY_STRING.sub("?<redacted>", text)
    return redacted


def describe_files(paths: list[Path]) -> tuple[float, str]:
    """Return the total size in MB and a short "count x suffix" summary of downloaded files."""
    total_bytes = 0
    suffix_counts: dict[str, int] = {}
    for path in paths:
        total_bytes += path.stat().st_size
        suffix = path.suffix.lower() or "(none)"
        suffix_counts[suffix] = suffix_counts.get(suffix, 0) + 1
    size_mb = total_bytes / BYTES_PER_MB
    summary = ", ".join(f"{count} x {suffix}" for suffix, count in sorted(suffix_counts.items()))
    return size_mb, summary


def result_row(
    tool: str,
    version: str,
    granularity: str,
    transfer: str,
    item_id: str,
    result: str,
    wall_time_s: float,
    files: list[Path],
    sidecar: str,
) -> str:
    """Format one Markdown table row for RESEARCH.md §3 (columns in `RESULT_HEADER`)."""
    size_mb, summary = describe_files(files)
    # Some library errors span several lines; one table row per item needs them on one line.
    one_line_result = " ".join(result.split())
    row = (
        f"| {tool} | {version} | {granularity} | {transfer} | {item_id} | {one_line_result} "
        f"| {wall_time_s:.1f} | {size_mb:.1f} | {summary} | {sidecar} |"
    )
    return row
