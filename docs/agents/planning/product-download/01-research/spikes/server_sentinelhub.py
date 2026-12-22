"""
Request a spike row's bands over STREAM_AOI from the Sentinel Hub Process API on CDSE, on the raw subset's grid.

Run from the repo root with `uv run --env-file .env`, see the README in this folder.
"""

import json
import tarfile
import time
from pathlib import Path
from typing import Annotated

import numpy as np
import pystac
import requests
import typer
from common import check_output, redact, search_items
from server_common import (
    HTTP_TIMEOUT_S,
    R6_REFERENCE_DIR,
    SERVER_HEADER,
    client_credentials_token,
    compare,
    day_range,
    grid_bounds,
    reference,
    save_with_rerun_check,
)

from geospatial_tools.stac.copernicus.auth import get_copernicus_token

TOOL = "sentinelhub"
VERSION = "Process API v1"
PROCESS_URL = "https://sh.dataspace.copernicus.eu/api/v1/process"
# Landsat L1 (`landsat-ot-l1`) offers REFLECTANCE only, no DN; S2 L2A offers DN, with the processing-baseline offset
# removed unless `harmonizeValues` is false.
REQUESTS = {
    "R5": {
        "type": "sentinel-2-l2a",
        "bands": ["B04", "B08"],
        "units": "DN",
        "sample_type": "UINT16",
        "processing": {"harmonizeValues": False},
    },
    "R6": {"type": "landsat-ot-l1", "bands": ["B04", "B05"], "units": "REFLECTANCE", "sample_type": "FLOAT32"},
}
LANDSAT_BAND_NUMBERS = (4, 5)


def evalscript(bands: list[str], units: str, sample_type: str) -> str:
    """Evalscript returning the bands unchanged."""
    returned = ", ".join(f"sample.{band}" for band in bands)
    script = (
        "//VERSION=3\n"
        "function setup() {\n"
        f"  return {{input: [{{bands: {json.dumps(bands)}, units: '{units}'}}], "
        f"output: {{bands: {len(bands)}, sampleType: '{sample_type}'}}}};\n"
        "}\n"
        f"function evaluatePixel(sample) {{ return [{returned}]; }}\n"
    )
    return script


def landsat_toa_reflectance(item_id: str, dn: np.ndarray) -> np.ndarray:
    """Convert USGS L1 DN to sun-corrected TOA reflectance with the MTL coefficients in the TASK-011 bundle."""
    bundle = R6_REFERENCE_DIR / item_id / f"{item_id}.tar"
    with tarfile.open(bundle) as archive:
        member = archive.extractfile(f"{item_id}_MTL.json")
        metadata = json.load(member)["LANDSAT_METADATA_FILE"]
    rescaling = metadata["LEVEL1_RADIOMETRIC_RESCALING"]
    sun_elevation = np.deg2rad(float(metadata["IMAGE_ATTRIBUTES"]["SUN_ELEVATION"]))
    layers = []
    for band_dn, number in zip(dn, LANDSAT_BAND_NUMBERS, strict=True):
        multiplier = float(rescaling[f"REFLECTANCE_MULT_BAND_{number}"])
        offset = float(rescaling[f"REFLECTANCE_ADD_BAND_{number}"])
        reflectance = (band_dn * multiplier + offset) / np.sin(sun_elevation)
        layers.append(reflectance)
    stacked = np.stack(layers).astype(np.float32)
    return stacked


def process_request(row: str, item: pystac.Item, profile: dict) -> dict:
    """Process API body asking for the item's day on the raw grid."""
    spec = REQUESTS[row]
    start, end = day_range(item)
    data_source: dict = {
        "type": spec["type"],
        "dataFilter": {"timeRange": {"from": f"{start}T00:00:00Z", "to": f"{end}T00:00:00Z"}},
    }
    if "processing" in spec:
        data_source["processing"] = spec["processing"]
    epsg = profile["crs"].to_epsg()
    body = {
        "input": {
            "bounds": {
                "bbox": list(grid_bounds(profile)),
                "properties": {"crs": f"http://www.opengis.net/def/crs/EPSG/0/{epsg}"},
            },
            "data": [data_source],
        },
        "output": {
            "width": profile["width"],
            "height": profile["height"],
            "responses": [{"identifier": "default", "format": {"type": "image/tiff"}}],
        },
        "evalscript": evalscript(bands=spec["bands"], units=spec["units"], sample_type=spec["sample_type"]),
    }
    return body


def main(
    row: Annotated[str, typer.Option(help="R5 (S2 L2A) or R6 (Landsat C2 L1).")] = "R5",
    out: Annotated[Path, typer.Option(help="Output directory.")] = Path("data/spikes/sentinelhub"),
    auth: Annotated[str, typer.Option(help="password (cdse-public) or client (SCI_HUB_CLIENT_*).")] = "password",
) -> None:
    """Request each item's day from Sentinel Hub and print one Markdown result row per item."""
    token = get_copernicus_token()
    if auth == "client":
        token = client_credentials_token()
    headers = {"Authorization": f"Bearer {token}"}

    typer.echo(SERVER_HEADER)
    for item in search_items(row):
        start = time.perf_counter()
        quota = "-"
        grid = "-"
        vs_raw = "-"
        vs_previous = "-"
        try:
            raw, profile = reference(row=row, item=item)
            if row == "R6":
                raw = landsat_toa_reflectance(item_id=item.id, dn=raw)
            body = process_request(row=row, item=item, profile=profile)
            response = requests.post(PROCESS_URL, json=body, headers=headers, timeout=HTTP_TIMEOUT_S)
            quota = f"{float(response.headers.get('x-processingunits-spent', 'nan')):.3f} PU"
            response.raise_for_status()
            target = out / row / f"{item.id}.tif"
            vs_previous = save_with_rerun_check(content=response.content, target=target)
            grid, vs_raw = compare(output=target, raw=raw, raw_profile=profile)
            result = check_output(target)
        except requests.HTTPError as error:
            result = redact(f"error: HTTP {error.response.status_code}: {error.response.text[:300]}")
        except Exception as error:  # any failure is a spike result, not a crash
            result = redact(f"error: {type(error).__name__}: {error}")
        wall_time_s = time.perf_counter() - start
        one_line_result = " ".join(result.split())
        typer.echo(
            f"| {TOOL} | {VERSION} | {row} | {item.id} | {one_line_result} | {wall_time_s:.1f} | {quota} "
            f"| {grid} | {vs_raw} | {vs_previous} |"
        )


if __name__ == "__main__":
    typer.run(main)
