"""
Raw references, grid checks and rerun checks shared by the server-side spikes (openEO, Sentinel Hub, Earth Engine).

Each service is asked for the exact grid of the raw subset (CRS, transform, size), so outputs compare pixel by pixel.
Throwaway research code: never imported by `src/`. See the README in this folder.
"""

import os
import tempfile
from datetime import timedelta
from pathlib import Path

import numpy as np
import pystac
import rasterio
import requests
from common import STREAM_AOI, read_window
from rasterio.transform import array_bounds

SERVER_HEADER = (
    "| service | version | row | item id | result | wall time (s) | quota used | output grid | vs raw | vs previous run |\n"
    "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"
)
CDSE_TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
HTTP_TIMEOUT_S = 120
# Raw references written by earlier spikes: TASK-005 subsets (R5) and TASK-011 USGS band files (R6).
R5_REFERENCE_DIR = Path("data/spikes/streaming-https")
R6_REFERENCE_DIR = Path("data/spikes/r6-usgs")
R6_BAND_FILES = ("B4", "B5")


def reference(row: str, item: pystac.Item) -> tuple[np.ndarray, dict]:
    """
    Raw pixels over `STREAM_AOI` for one item, shaped (band, row, col), with their grid profile.

    Raises:
        FileNotFoundError: If the earlier spike's output is missing (run TASK-005 / TASK-011 first).
    """
    if row == "R5":
        path = R5_REFERENCE_DIR / f"{item.id}_subset.tif"
        with rasterio.open(path) as dataset:
            bands = dataset.read()
            profile = {
                "crs": dataset.crs,
                "transform": dataset.transform,
                "width": dataset.width,
                "height": dataset.height,
                "nodata": dataset.nodata,
            }
        return bands, profile

    layers = []
    profile = {}
    for band in R6_BAND_FILES:
        path = R6_REFERENCE_DIR / item.id / f"{item.id}_{band}.TIF"
        if not path.exists():
            raise FileNotFoundError(path)
        data, profile = read_window(href=str(path), aoi=STREAM_AOI)
        layers.append(data)
    bands = np.stack(layers)
    return bands, profile


def grid_bounds(profile: dict) -> tuple[float, float, float, float]:
    """(west, south, east, north) of a profile's grid, in its CRS."""
    west, south, east, north = array_bounds(profile["height"], profile["width"], profile["transform"])
    return west, south, east, north


def day_range(item: pystac.Item) -> tuple[str, str]:
    """ISO start and exclusive end of the item's acquisition day (UTC)."""
    day = item.datetime.date()
    next_day = day + timedelta(days=1)
    return day.isoformat(), next_day.isoformat()


def client_credentials_token() -> str:
    """CDSE token from the OAuth client in `SCI_HUB_CLIENT_ID` / `SCI_HUB_CLIENT_SECRET` (Sentinel Hub dashboard)."""
    payload = {
        "grant_type": "client_credentials",
        "client_id": os.environ["SCI_HUB_CLIENT_ID"],
        "client_secret": os.environ["SCI_HUB_CLIENT_SECRET"],
    }
    response = requests.post(CDSE_TOKEN_URL, data=payload, timeout=HTTP_TIMEOUT_S)
    response.raise_for_status()
    token: str = response.json()["access_token"]
    return token


def compare(output: Path, raw: np.ndarray, raw_profile: dict) -> tuple[str, str]:
    """
    Describe the output grid and, when it matches the raw grid, the per-band difference (output minus raw).

    Returns:
        The output grid summary and the comparison with the raw pixels.
    """
    with rasterio.open(output) as dataset:
        values = dataset.read()
        epsg = None
        if dataset.crs:
            epsg = dataset.crs.to_epsg()
        size = f"{dataset.width} x {dataset.height}"
        grid = f"EPSG:{epsg}, {dataset.res[0]:g} m, {size}, {dataset.dtypes[0]}, nodata {dataset.nodata}"
        same_crs = dataset.crs == raw_profile["crs"]
        same_transform = dataset.transform.almost_equals(raw_profile["transform"])
    if not same_crs or not same_transform or values.shape != raw.shape:
        mismatch = f"grid differs (raw {raw.shape}, {raw_profile['transform'][0]:g} m)"
        return grid, mismatch

    difference = values.astype(np.float64) - raw.astype(np.float64)
    parts = []
    for index, band_difference in enumerate(difference, start=1):
        absolute = np.abs(band_difference)
        equal_share = float(np.mean(band_difference == 0))
        parts.append(
            f"b{index}: mean {band_difference.mean():+.4g}, max abs {absolute.max():.4g}, equal {equal_share:.0%}"
        )
    summary = "; ".join(parts)
    return grid, summary


def save_with_rerun_check(content: bytes, target: Path) -> str:
    """
    Write a GeoTIFF response to `target`, comparing its pixels with the previous run's file if there is one (V4).

    Returns:
        "first run", "same pixels", or how the pixels differ.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".tif", delete=False) as temporary:
        temporary.write(content)
    temporary_path = Path(temporary.name)

    verdict = "first run"
    if target.exists():
        with rasterio.open(target) as previous, rasterio.open(temporary_path) as current:
            previous_values = previous.read()
            current_values = current.read()
        verdict = "same pixels"
        if previous_values.shape != current_values.shape:
            verdict = f"shape changed {previous_values.shape} -> {current_values.shape}"
        elif not np.array_equal(previous_values, current_values):
            changed = float(np.mean(previous_values != current_values))
            verdict = f"pixels differ ({changed:.1%} changed)"
    temporary_path.replace(target)
    return verdict
