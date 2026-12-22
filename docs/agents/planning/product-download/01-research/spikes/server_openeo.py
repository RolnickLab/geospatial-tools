"""
Request a spike row's bands over STREAM_AOI from openEO on CDSE (synchronous `/result`), on the raw subset's grid.

Run from the repo root with `uv run --with openeo --env-file .env`, see the README in this folder.
"""

import importlib.metadata
import os
import time
from pathlib import Path
from typing import Annotated

import openeo
import typer
from common import check_output, redact, search_items
from server_common import SERVER_HEADER, compare, day_range, grid_bounds, reference, save_with_rerun_check

from geospatial_tools.stac.copernicus.auth import get_copernicus_token

TOOL = "openeo"
OPENEO_URL = "https://openeo.dataspace.copernicus.eu"
# CDSE openEO lists no Landsat Level-1 collection (only LANDSAT_BIMONTHLY_MOSAIC, checked 2026-12-22), so R6 is absent.
COLLECTIONS = {"R5": ("SENTINEL2_L2A", ["B04", "B08"])}
SYNC_TIMEOUT_S = 600


def connect(auth: str) -> openeo.Connection:
    """Connect with a `cdse-public` password-grant token, or the Sentinel Hub dashboard OAuth client."""
    connection = openeo.connect(OPENEO_URL)
    if auth == "client":
        connection.authenticate_oidc_client_credentials(
            client_id=os.environ["SCI_HUB_CLIENT_ID"], client_secret=os.environ["SCI_HUB_CLIENT_SECRET"]
        )
        return connection
    connection.authenticate_oidc_access_token(access_token=get_copernicus_token(), provider_id="CDSE")
    return connection


def main(
    row: Annotated[str, typer.Option(help="R5 (S2 L2A); R6 prints not offered.")] = "R5",
    out: Annotated[Path, typer.Option(help="Output directory.")] = Path("data/spikes/openeo"),
    auth: Annotated[str, typer.Option(help="password (cdse-public) or client (SCI_HUB_CLIENT_*).")] = "password",
) -> None:
    """Request each item's day from openEO and print one Markdown result row per item."""
    version = f"openeo {importlib.metadata.version('openeo')}"
    typer.echo(SERVER_HEADER)
    if row not in COLLECTIONS:
        typer.echo(
            f"| {TOOL} | {version} | {row} | - | not offered: no Level-1 collection for this row | - | - | - | - | - |"
        )
        return
    collection, bands = COLLECTIONS[row]
    connection = connect(auth=auth)

    for item in search_items(row):
        start = time.perf_counter()
        quota = "-"
        grid = "-"
        vs_raw = "-"
        vs_previous = "-"
        try:
            raw, profile = reference(row=row, item=item)
            west, south, east, north = grid_bounds(profile)
            extent = {"west": west, "south": south, "east": east, "north": north, "crs": profile["crs"].to_epsg()}
            day_start, day_end = day_range(item)
            cube = connection.load_collection(
                collection, spatial_extent=extent, temporal_extent=[day_start, day_end], bands=bands
            )
            cube = cube.save_result(format="GTiff")
            # `/result` directly (not `cube.download`) to keep the response headers, which carry the cost.
            response = connection.post(
                "/result", json={"process": {"process_graph": cube.flat_graph()}}, timeout=SYNC_TIMEOUT_S
            )
            quota = response.headers.get("OpenEO-Costs", "-")
            target = out / row / f"{item.id}.tif"
            vs_previous = save_with_rerun_check(content=response.content, target=target)
            grid, vs_raw = compare(output=target, raw=raw, raw_profile=profile)
            result = check_output(target)
        except Exception as error:  # any failure is a spike result, not a crash
            result = redact(f"error: {type(error).__name__}: {error}")
        wall_time_s = time.perf_counter() - start
        one_line_result = " ".join(result.split())
        typer.echo(
            f"| {TOOL} | {version} | {row} | {item.id} | {one_line_result} | {wall_time_s:.1f} | {quota} "
            f"| {grid} | {vs_raw} | {vs_previous} |"
        )


if __name__ == "__main__":
    typer.run(main)
