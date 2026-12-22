"""
Download a spike row's Landsat items from USGS through the M2M API, per band or as product bundles.

Run from the repo root, see the README in this folder.
"""

import hashlib
import tempfile
import time
from pathlib import Path
from typing import Annotated

import requests
import typer
from common import RESULT_HEADER, ROWS, check_files, redact, result_row, search_items

from geospatial_tools.stac.usgs_landsat.auth import build_usgs_session

TOOL = "usgs-m2m"
VERSION = "M2M stable"
M2M_URL = "https://m2m.cr.usgs.gov/api/api/json/stable/"
DATASET = "landsat_ot_c2_l1"
SCENE_LIST_ID = "geospatial-tools-spike"
BUNDLE_PRODUCT_NAME = "Landsat Collection 2 Level-1 Product Bundle"
BUNDLE_SUFFIX = ".tar"
CHUNK_BYTES = 8 * 1024 * 1024
REQUEST_TIMEOUT_S = 120
PREPARE_POLL_S = 15
PREPARE_TIMEOUT_S = 900
# M2M caps download labels at 50 characters; band file names are longer.
LABEL_HASH_CHARS = 16

M2mFile = dict[str, str | int]


def m2m(session: requests.Session, endpoint: str, payload: dict[str, object]) -> object:
    """
    Call one M2M endpoint and return its `data`.

    Raises:
        RuntimeError: On a non-JSON answer (M2M serves HTML 403 pages without download access) or an M2M error code.
    """
    response = session.post(M2M_URL + endpoint, json=payload, timeout=REQUEST_TIMEOUT_S)
    content_type = response.headers.get("Content-Type", "")
    if "json" not in content_type:
        raise RuntimeError(f"{endpoint}: HTTP {response.status_code} {content_type}")
    body = response.json()
    if body.get("errorCode"):
        raise RuntimeError(f"{endpoint}: {body['errorCode']}: {body.get('errorMessage')}")
    data = body["data"]
    return data


def select_files(options: list[dict], display_id: str, granularity: str, bands: tuple[str, ...]) -> list[M2mFile]:
    """
    Pick the files to download from `download-options`: the product bundle, or one band file per band.

    Raises:
        LookupError: If a wanted file is not offered or not available.
    """
    if granularity == "product":
        bundles = [o for o in options if o.get("productName") == BUNDLE_PRODUCT_NAME and o.get("available")]
        if not bundles:
            raise LookupError(f"{display_id}: no available product bundle")
        bundle = bundles[0]
        bundle_file = {
            "entityId": bundle["entityId"],
            "productId": bundle["id"],
            "name": display_id + BUNDLE_SUFFIX,
        }
        return [bundle_file]

    # Every option repeats the same band files under secondaryDownloads; keep the first available copy of each.
    secondary = [file for option in options for file in option.get("secondaryDownloads") or []]
    band_files = []
    for band in bands:
        band_name = f"{display_id}_{band}.TIF"
        matches = [file for file in secondary if file.get("displayId") == band_name and file.get("available")]
        if not matches:
            raise LookupError(f"{band_name}: not offered or not available")
        match = matches[0]
        band_file = {
            "entityId": match["entityId"],
            "productId": match["id"],
            "name": band_name,
        }
        band_files.append(band_file)
    return band_files


def request_url(session: requests.Session, file: M2mFile) -> str:
    """
    Request one file and return its signed download URL, waiting while M2M prepares it.

    Raises:
        RuntimeError: If M2M reports the request as failed.
        TimeoutError: If the file is not ready within `PREPARE_TIMEOUT_S`.
    """
    name_hash = hashlib.sha256(str(file["name"]).encode()).hexdigest()
    label = f"spike-{name_hash[:LABEL_HASH_CHARS]}"
    download = {"entityId": file["entityId"], "productId": file["productId"]}
    requested = m2m(session, "download-request", {"downloads": [download], "label": label})
    if requested["failed"]:
        raise RuntimeError(f"download-request failed: {requested['failed']}")
    available = requested["availableDownloads"]
    deadline = time.monotonic() + PREPARE_TIMEOUT_S
    while not available:
        if time.monotonic() > deadline:
            raise TimeoutError(f"{file['name']}: not ready after {PREPARE_TIMEOUT_S} s")
        time.sleep(PREPARE_POLL_S)
        retrieved = m2m(session, "download-retrieve", {"label": label})
        available = retrieved["available"]
    url = available[0]["url"]
    return url


def fetch(url: str, target: Path) -> None:
    """
    Stream a signed URL to `target` via a temp file in its folder, so only complete files get the final name.

    Raises:
        OSError: If fewer bytes arrive than `Content-Length` announces.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    # The URL is signed, so no session or auth header.
    with requests.get(url, stream=True, timeout=REQUEST_TIMEOUT_S) as response:
        response.raise_for_status()
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False, suffix=".part") as temp_file:
            for chunk in response.iter_content(chunk_size=CHUNK_BYTES):
                temp_file.write(chunk)
    temp_path = Path(temp_file.name)
    expected_bytes = int(response.headers.get("Content-Length", 0))
    received_bytes = temp_path.stat().st_size
    if expected_bytes and received_bytes != expected_bytes:
        temp_path.unlink()
        raise OSError(f"{target.name}: {received_bytes} of {expected_bytes} bytes")
    temp_path.replace(target)


def download_item(
    session: requests.Session, display_id: str, granularity: str, bands: tuple[str, ...], out: Path
) -> tuple[str, list[Path]]:
    """
    Download one scene's files; a rerun skips files already on disk (complete, since `fetch` renames only then).

    Returns:
        The result ("ok", with the skipped count on reruns, or the problems found) and the files on disk.
    """
    scene = {"listId": SCENE_LIST_ID, "datasetName": DATASET, "idField": "displayId", "entityIds": [display_id]}
    m2m(session, "scene-list-add", scene)
    try:
        options_payload = {"listId": SCENE_LIST_ID, "datasetName": DATASET, "includeSecondaryFileGroups": True}
        options = m2m(session, "download-options", options_payload)
    finally:
        m2m(session, "scene-list-remove", {"listId": SCENE_LIST_ID})
    files = select_files(options=options, display_id=display_id, granularity=granularity, bands=bands)

    paths = []
    skipped = 0
    for file in files:
        target = out / display_id / str(file["name"])
        paths.append(target)
        # No check against `download-options` `filesize`: it under-reports bundles by 160-220 KB (2026-12-22).
        if target.exists():
            skipped += 1
            continue
        url = request_url(session=session, file=file)
        fetch(url=url, target=target)

    result = check_files(files=paths, expected_count=len(files))
    if skipped:
        result = f"{result} ({skipped} of {len(files)} already on disk, skipped)"
    return result, paths


def main(
    row: Annotated[str, typer.Option(help="Spike row key; only Landsat C2 L1 rows (R6).")] = "R6",
    out: Annotated[Path, typer.Option(help="Output directory.")] = Path("data/spikes/r6-usgs"),
    granularity: Annotated[str, typer.Option(help="asset or product.")] = "asset",
) -> None:
    """Download the row's items (found on its STAC catalog, same Landsat display ids) from USGS M2M."""
    bands = ROWS[row].assets
    session = build_usgs_session()
    typer.echo(RESULT_HEADER)
    try:
        for item in search_items(row):
            start = time.perf_counter()
            try:
                result, files = download_item(
                    session=session, display_id=item.id, granularity=granularity, bands=bands, out=out
                )
            except Exception as error:  # any failure is a spike result, not a crash
                result = redact(f"error: {type(error).__name__}: {error}")
                files = []
            wall_time_s = time.perf_counter() - start
            existing = [path for path in files if path.exists()]
            line = result_row(
                tool=TOOL,
                version=VERSION,
                granularity=granularity,
                transfer="HTTPS",
                item_id=item.id,
                result=result,
                wall_time_s=wall_time_s,
                files=existing,
                sidecar="no",
            )
            typer.echo(line)
    finally:
        m2m(session, "logout", {})


if __name__ == "__main__":
    typer.run(main)
