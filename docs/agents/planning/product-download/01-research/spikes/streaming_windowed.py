"""
Read only the STREAM_AOI window of a spike row's band assets, straight from the remote files (GDAL range reads).

Run from the repo root with `uv run --with psutil --env-file .env`, see the README in this folder.
"""

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Annotated

import numpy as np
import planetary_computer
import psutil
import pystac
import rasterio
import requests
import typer
from common import (
    BYTES_PER_MB,
    CDSE_STAC_URL,
    ROWS,
    STREAM_AOI,
    check_output,
    redact,
    search_items,
)
from rasterio.warp import transform_bounds
from rasterio.windows import Window, from_bounds
from shapely.geometry import box, mapping

from geospatial_tools.stac.copernicus.auth import get_copernicus_token

TOOL = "gdal-windowed"
AOI_CRS = "EPSG:4326"
HTTP_TIMEOUT_S = 60
RESULT_HEADER = (
    "| tool | version | transfer | item id | result | wall time (s) | MB received | full assets (MB) | received / full "
    "| output |\n| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"
)
# Skip the directory listing GDAL does on open: one request less per file, and CDSE OData URLs have no directory.
BASE_GDAL_OPTIONS = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR"}
# odc-stac reads proj:* and nodata / data_type only when the item declares these extensions.
SIDECAR_EXTENSIONS = [
    "https://stac-extensions.github.io/projection/v2.0.0/schema.json",
    "https://stac-extensions.github.io/raster/v2.0.0/schema.json",
]


def gdal_options(catalog_url: str, transfer: str, token: str | None) -> dict[str, str]:
    """GDAL settings for the row: none for PC (signed URLs), a bearer header for CDSE HTTPS, the endpoint for CDSE
    S3."""
    options = dict(BASE_GDAL_OPTIONS)
    if catalog_url != CDSE_STAC_URL:
        return options
    if transfer == "https":
        options["GDAL_HTTP_HEADERS"] = f"Authorization: Bearer {token}"
        return options
    # Keys come from AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY; GDAL wants the endpoint host without the scheme.
    endpoint_host = os.environ["COPERNICUS_S3_ENDPOINT"].split("://")[-1]
    options["AWS_S3_ENDPOINT"] = endpoint_host
    options["AWS_VIRTUAL_HOSTING"] = "FALSE"
    return options


def https_href(item: pystac.Item, key: str, catalog_url: str) -> str:
    """The asset's HTTPS URL: signed for PC, the `alternate.https` href for CDSE."""
    asset = item.assets[key]
    if catalog_url != CDSE_STAC_URL:
        signed = planetary_computer.sign(asset.href)
        return signed
    alternate_href: str = asset.extra_fields["alternate"]["https"]["href"]
    return alternate_href


def read_href(item: pystac.Item, key: str, catalog_url: str, transfer: str) -> str:
    """The href GDAL opens: HTTPS, or the native `s3://` href for CDSE over S3."""
    if catalog_url == CDSE_STAC_URL and transfer == "s3":
        return item.assets[key].href
    href = https_href(item=item, key=key, catalog_url=catalog_url)
    return href


def remote_size_bytes(url: str, headers: dict[str, str]) -> int:
    """Full file size from a one-byte range request (`Content-Range: bytes 0-0/<size>`)."""
    range_headers = dict(headers)
    range_headers["Range"] = "bytes=0-0"
    response = requests.get(url, headers=range_headers, timeout=HTTP_TIMEOUT_S)
    response.raise_for_status()
    total = int(response.headers["Content-Range"].split("/")[-1])
    return total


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


def write_cog(bands: list[np.ndarray], profile: dict, target: Path) -> None:
    """Write the bands as one COG through a temporary file in the target folder, then rename it into place."""
    cog_profile = dict(profile)
    cog_profile.update(driver="COG", count=len(bands), compress="deflate")
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".tif", delete=False) as temporary:
        temporary_path = Path(temporary.name)
    with rasterio.open(temporary_path, "w", **cog_profile) as output:
        for index, band in enumerate(bands, start=1):
            output.write(band, index)
    temporary_path.replace(target)


def write_sidecar(
    item: pystac.Item, cog_path: Path, keys: list[str], aoi: tuple[float, float, float, float], profile: dict
) -> Path:
    """Write a STAC item for the subset: grid metadata odc-stac can load, and a `derived_from` link to the source."""
    subset = pystac.Item(
        id=f"{item.id}_subset",
        geometry=mapping(box(*aoi)),
        bbox=list(aoi),
        datetime=item.datetime,
        properties=dict(item.properties),
        stac_extensions=list(SIDECAR_EXTENSIONS),
    )
    subset.add_asset(
        "subset",
        pystac.Asset(
            href=cog_path.name,
            media_type=pystac.MediaType.COG,
            roles=["data"],
            extra_fields={
                "source_asset_keys": keys,
                "bands": [{"name": key} for key in keys],
                "proj:code": profile["crs"].to_string(),
                "proj:shape": [profile["height"], profile["width"]],
                "proj:transform": list(profile["transform"])[:6],
                "nodata": profile["nodata"],
                "data_type": str(profile["dtype"]),
            },
        ),
    )
    subset.add_link(pystac.Link(rel="derived_from", target=item.get_self_href(), media_type=pystac.MediaType.JSON))
    sidecar_path = cog_path.with_suffix(".json")
    sidecar_path.write_text(json.dumps(subset.to_dict(include_self_link=False), indent=2))
    return sidecar_path


def stream_item(
    item: pystac.Item, row: str, transfer: str, token: str | None, out: Path, write: bool
) -> tuple[str, int, int, str]:
    """
    Read the AOI window of each band asset of one item.

    Returns:
        The result, bytes received (approximate, whole machine), full size of the band files in bytes, and the output.
    """
    spec = ROWS[row]
    size_headers: dict[str, str] = {}
    if spec.catalog_url == CDSE_STAC_URL:
        size_headers["Authorization"] = f"Bearer {token}"

    received_before = psutil.net_io_counters().bytes_recv
    bands = []
    profile: dict = {}
    with rasterio.Env(**gdal_options(catalog_url=spec.catalog_url, transfer=transfer, token=token)):
        for key in spec.assets:
            href = read_href(item=item, key=key, catalog_url=spec.catalog_url, transfer=transfer)
            data, profile = read_window(href=href, aoi=STREAM_AOI)
            bands.append(data)
    received = psutil.net_io_counters().bytes_recv - received_before

    full_size = 0
    for key in spec.assets:
        url = https_href(item=item, key=key, catalog_url=spec.catalog_url)
        full_size += remote_size_bytes(url=url, headers=size_headers)

    result = f"ok: {len(bands)} x {bands[0].shape[1]} x {bands[0].shape[0]} px"
    output = "-"
    if write:
        out.mkdir(parents=True, exist_ok=True)
        cog_path = out / f"{item.id}_subset.tif"
        write_cog(bands=bands, profile=profile, target=cog_path)
        sidecar_path = write_sidecar(
            item=item, cog_path=cog_path, keys=list(spec.assets), aoi=STREAM_AOI, profile=profile
        )
        output = f"{cog_path.name} ({check_output(cog_path)}) + {sidecar_path.name}"
    return result, received, full_size, output


def main(
    row: Annotated[str, typer.Option(help="Spike row key: R1 (PC COG) or R5 (CDSE JP2).")] = "R1",
    out: Annotated[Path, typer.Option(help="Output directory for --write-cog.")] = Path("data/spikes/streaming"),
    transfer: Annotated[str, typer.Option(help="https or s3 (s3 only for CDSE rows).")] = "https",
    write_cog_output: Annotated[
        bool, typer.Option("--write-cog", help="Write the subset as a COG plus a sidecar STAC item.")
    ] = False,
) -> None:
    """Read the STREAM_AOI window of the row's band assets and print one Markdown result row per item."""
    spec = ROWS[row]
    version = f"rasterio {rasterio.__version__}, GDAL {rasterio.__gdal_version__}"
    token = None
    if spec.catalog_url == CDSE_STAC_URL:
        token = get_copernicus_token()
    transfer_label = "HTTPS"
    if spec.catalog_url == CDSE_STAC_URL:
        transfer_label = transfer.upper()

    typer.echo(RESULT_HEADER)
    for item in search_items(row):
        start = time.perf_counter()
        received = 0
        full_size = 0
        output = "-"
        try:
            result, received, full_size, output = stream_item(
                item=item, row=row, transfer=transfer, token=token, out=out, write=write_cog_output
            )
        except Exception as error:  # any failure is a spike result, not a crash
            result = redact(f"error: {type(error).__name__}: {error}")
        wall_time_s = time.perf_counter() - start
        ratio = "-"
        if full_size:
            ratio = f"{received / full_size:.1%}"
        one_line_result = " ".join(result.split())
        typer.echo(
            f"| {TOOL} | {version} | {transfer_label} | {item.id} | {one_line_result} | {wall_time_s:.1f} "
            f"| {received / BYTES_PER_MB:.1f} | {full_size / BYTES_PER_MB:.1f} | {ratio} | {output} |"
        )


if __name__ == "__main__":
    typer.run(main)
