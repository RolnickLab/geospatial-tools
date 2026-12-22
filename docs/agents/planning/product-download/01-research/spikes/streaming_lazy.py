"""
Load the STREAM_AOI subset of a spike row's band assets lazily with odc-stac, then compute it.

Also reports whether each item carries the `proj:*` and `raster:bands` metadata `odc.stac.load()` relies on.

Run from the repo root with `uv run --with odc-stac --env-file .env`, see the README in this folder.
"""

import importlib.metadata
import time
from pathlib import Path
from typing import Annotated

import planetary_computer
import psutil
import pystac
import typer
from common import BYTES_PER_MB, CDSE_STAC_URL, ROWS, STREAM_AOI, redact, search_items
from odc.stac import configure_rio, load
from streaming_windowed import gdal_options, https_href

from geospatial_tools.stac.copernicus.auth import get_copernicus_token

TOOL = "odc-stac"
PROJ_FIELDS = ("proj:shape", "proj:transform")
PROJ_CRS_FIELDS = ("proj:code", "proj:epsg", "proj:wkt2")
RASTER_BAND_FIELDS = ("nodata", "data_type")
RESULT_HEADER = (
    "| tool | version | transfer | item id | result | wall time (s) | MB received | metadata gaps |\n"
    "| --- | --- | --- | --- | --- | --- | --- | --- |"
)


def metadata_gaps(item: pystac.Item, keys: tuple[str, ...]) -> str:
    """List the `proj:*`, `nodata` and `data_type` fields missing from the item's band assets (any STAC layout)."""
    gaps = []
    for key in keys:
        fields = dict(item.properties)
        fields.update(item.assets[key].extra_fields)
        missing = [name for name in PROJ_FIELDS if name not in fields]
        has_crs = any(name in fields for name in PROJ_CRS_FIELDS)
        if not has_crs:
            missing.append("proj CRS")
        # Raster extension v1 nests nodata / data_type in `raster:bands`; STAC 1.1 (raster v2) puts them on the asset
        # or in `bands`.
        band_fields = dict(fields)
        for list_name in ("raster:bands", "bands"):
            band_list = fields.get(list_name) or [{}]
            band_fields.update(band_list[0])
        missing.extend(name for name in RASTER_BAND_FIELDS if name not in band_fields)
        if missing:
            gaps.append(f"{key}: {', '.join(missing)}")
    if not gaps:
        return "none"
    summary = "; ".join(gaps)
    return summary


def with_https_hrefs(item: pystac.Item, keys: tuple[str, ...]) -> pystac.Item:
    """Copy of a CDSE item whose band hrefs are the `alternate.https` hrefs (odc-stac reads `href` only)."""
    https_item = item.clone()
    for key in keys:
        https_item.assets[key].href = https_href(item=item, key=key, catalog_url=CDSE_STAC_URL)
    return https_item


def load_item(item: pystac.Item, row: str, transfer: str) -> tuple[str, int]:
    """
    Build the lazy odc-stac load for one item over STREAM_AOI and compute it.

    Returns:
        The result and the bytes received while computing (approximate, whole machine).
    """
    spec = ROWS[row]
    source_item = item
    patch_url = None
    if spec.catalog_url != CDSE_STAC_URL:
        patch_url = planetary_computer.sign
    if spec.catalog_url == CDSE_STAC_URL and transfer == "https":
        source_item = with_https_hrefs(item=item, keys=spec.assets)

    received_before = psutil.net_io_counters().bytes_recv
    dataset = load([source_item], bands=list(spec.assets), bbox=STREAM_AOI, chunks={}, patch_url=patch_url)
    computed = dataset.compute()
    received = psutil.net_io_counters().bytes_recv - received_before

    first_band = computed[spec.assets[0]]
    sizes = " x ".join(f"{dim} {size}" for dim, size in first_band.sizes.items())
    result = (
        f"ok: {len(computed.data_vars)} bands, {sizes}, {first_band.dtype}, nodata {first_band.attrs.get('nodata')}"
    )
    return result, received


def main(
    row: Annotated[str, typer.Option(help="Spike row key: R1 (PC COG) or R5 (CDSE JP2).")] = "R1",
    out: Annotated[Path, typer.Option(help="Unused: kept for the shared spike CLI.")] = Path("data/spikes/streaming"),
    transfer: Annotated[str, typer.Option(help="https or s3 (s3 only for CDSE rows).")] = "https",
) -> None:
    """Load the STREAM_AOI subset of the row's band assets with odc-stac and print one Markdown result row per item."""
    spec = ROWS[row]
    version = importlib.metadata.version("odc-stac")
    token = None
    transfer_label = "HTTPS"
    if spec.catalog_url == CDSE_STAC_URL:
        token = get_copernicus_token()
        transfer_label = transfer.upper()
    # odc-stac reads through rasterio; configure_rio applies the GDAL settings to the threads it loads with.
    configure_rio(cloud_defaults=True, **gdal_options(catalog_url=spec.catalog_url, transfer=transfer, token=token))

    typer.echo(RESULT_HEADER)
    for item in search_items(row):
        gaps = metadata_gaps(item=item, keys=spec.assets)
        start = time.perf_counter()
        received = 0
        try:
            result, received = load_item(item=item, row=row, transfer=transfer)
        except Exception as error:  # any failure is a spike result, not a crash
            result = redact(f"error: {type(error).__name__}: {error}")
        wall_time_s = time.perf_counter() - start
        one_line_result = " ".join(result.split())
        typer.echo(
            f"| {TOOL} | {version} | {transfer_label} | {item.id} | {one_line_result} | {wall_time_s:.1f} "
            f"| {received / BYTES_PER_MB:.1f} | {gaps} |"
        )


if __name__ == "__main__":
    typer.run(main)
