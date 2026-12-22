"""
Request a spike row's bands over STREAM_AOI from Earth Engine (`computePixels`), on the raw subset's grid.

Run from the repo root with `uv run --with earthengine-api --env-file .env`, see the README in this folder.
"""

import importlib.metadata
import os
import time
from pathlib import Path
from typing import Annotated

import ee
import google.auth
import typer
from common import check_output, redact, search_items
from server_common import SERVER_HEADER, compare, reference, save_with_rerun_check

TOOL = "earthengine"
EE_SCOPES = ["https://www.googleapis.com/auth/earthengine", "https://www.googleapis.com/auth/cloud-platform"]
# Earth Engine images carry the product id of their source, so each item is picked exactly (no same-day mosaic).
# S2_SR_HARMONIZED removes the processing-baseline offset; the non-harmonized S2_SR is deprecated.
COLLECTIONS = {
    "R5": ("COPERNICUS/S2_SR_HARMONIZED", "PRODUCT_ID", ["B4", "B8"]),
    "R6": ("LANDSAT/LC08/C02/T1", "LANDSAT_PRODUCT_ID", ["B4", "B5"]),
}


def initialize(project: str) -> None:
    """Initialize with Application Default Credentials (gcloud login or `GOOGLE_APPLICATION_CREDENTIALS` key)."""
    credentials, _ = google.auth.default(scopes=EE_SCOPES)
    ee.Initialize(credentials=credentials, project=project)


def pixels_request(row: str, item_id: str, profile: dict) -> dict:
    """`computePixels` request for one product's bands on the raw grid."""
    collection_id, id_property, bands = COLLECTIONS[row]
    collection = ee.ImageCollection(collection_id).filter(ee.Filter.eq(id_property, item_id))
    image = ee.Image(collection.first()).select(bands)
    transform = profile["transform"]
    affine = {
        "scaleX": transform.a,
        "shearX": transform.b,
        "translateX": transform.c,
        "shearY": transform.d,
        "scaleY": transform.e,
        "translateY": transform.f,
    }
    request = {
        "expression": image,
        "fileFormat": "GEO_TIFF",
        "grid": {
            "dimensions": {"width": profile["width"], "height": profile["height"]},
            "affineTransform": affine,
            "crsCode": f"EPSG:{profile['crs'].to_epsg()}",
        },
    }
    return request


def main(
    row: Annotated[str, typer.Option(help="R5 (S2 L2A) or R6 (Landsat C2 L1).")] = "R5",
    out: Annotated[Path, typer.Option(help="Output directory.")] = Path("data/spikes/earthengine"),
    project: Annotated[str, typer.Option(help="Cloud project registered for Earth Engine.")] = os.environ.get(
        "EE_PROJECT", ""
    ),
) -> None:
    """Request each item's product from Earth Engine and print one Markdown result row per item."""
    version = f"earthengine-api {importlib.metadata.version('earthengine-api')}"
    initialize(project=project)
    typer.echo(SERVER_HEADER)
    for item in search_items(row):
        start = time.perf_counter()
        grid = "-"
        vs_raw = "-"
        vs_previous = "-"
        try:
            raw, profile = reference(row=row, item=item)
            request = pixels_request(row=row, item_id=item.id, profile=profile)
            content = ee.data.computePixels(request)
            target = out / row / f"{item.id}.tif"
            vs_previous = save_with_rerun_check(content=content, target=target)
            grid, vs_raw = compare(output=target, raw=raw, raw_profile=profile)
            result = check_output(target)
        except Exception as error:  # any failure is a spike result, not a crash
            result = redact(f"error: {type(error).__name__}: {error}")
        wall_time_s = time.perf_counter() - start
        one_line_result = " ".join(result.split())
        typer.echo(
            f"| {TOOL} | {version} | {row} | {item.id} | {one_line_result} | {wall_time_s:.1f} | - "
            f"| {grid} | {vs_raw} | {vs_previous} |"
        )


if __name__ == "__main__":
    typer.run(main)
