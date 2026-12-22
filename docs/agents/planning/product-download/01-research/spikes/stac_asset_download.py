"""
Download a spike row's items with stac-asset.

Run from the repo root with `uv run --with stac-asset --env-file .env`, see the README in this folder.
"""

import importlib.metadata
import os
import time
from pathlib import Path
from typing import Annotated

import pystac
import typer
from common import (
    CDSE_STAC_URL,
    RESULT_HEADER,
    ROWS,
    NotOfferedError,
    assets_for,
    check_files,
    files_under,
    redact,
    result_row,
    search_items,
)
from stac_asset import Config, blocking

TOOL = "stac-asset"
CDSE_TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
CDSE_CLIENT_ID = "cdse-public"
# CDSE allows 4 concurrent download connections per user (CDSE Quotas page).
CDSE_MAX_CONCURRENT_DOWNLOADS = 4
DEFAULT_MAX_CONCURRENT_DOWNLOADS = 500


def build_config(catalog_url: str, assets: list[str], transfer: str) -> Config:
    """Stac-asset settings: PC needs none; CDSE uses HTTPS alternates with OAuth2, or S3 with the AWS keys."""
    if catalog_url != CDSE_STAC_URL:
        config = Config(include=assets)
        return config
    if transfer == "s3":
        # stac-asset signs S3 requests only in requester-pays mode (anonymous otherwise, s3_client.py:142-145),
        # and CDSE rejects anonymous requests. Keys come from AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY.
        config = Config(include=assets, s3_endpoint_url=os.environ["COPERNICUS_S3_ENDPOINT"], s3_requester_pays=True)
        return config
    config = Config(
        include=assets,
        alternate_assets=["https"],
        oauth2_grant="password",
        oauth2_token_url=CDSE_TOKEN_URL,
        oauth2_client_id=CDSE_CLIENT_ID,
        oauth2_username=os.environ["COPERNICUS_USERNAME"],
        oauth2_password=os.environ["COPERNICUS_PASSWORD"],
    )
    return config


def download_item(
    item: pystac.Item, assets: list[str], item_dir: Path, config: Config, max_concurrent: int
) -> tuple[str, list[Path], str]:
    """
    Download the item's assets into `item_dir` and write the item JSON with local hrefs.

    Returns:
        The result ("ok" or the reason it failed), the downloaded files, and whether a sidecar was written.
    """
    local_item = blocking.download_item(
        item=item, directory=item_dir, config=config, max_concurrent_downloads=max_concurrent
    )
    files = []
    for key in assets:
        if key in local_item.assets:
            files.extend(files_under(Path(local_item.assets[key].href)))

    sidecars = list(item_dir.glob("*.json"))
    sidecar = "no"
    if sidecars:
        sidecar = f"yes ({sidecars[0].name})"

    result = check_files(files=files, expected_count=len(assets))
    return result, files, sidecar


def main(
    row: Annotated[str, typer.Option(help="Spike row key, e.g. R1.")] = "R1",
    out: Annotated[Path, typer.Option(help="Output directory.")] = Path("data/spikes/stac-asset"),
    granularity: Annotated[str, typer.Option(help="asset or product.")] = "asset",
    transfer: Annotated[str, typer.Option(help="https or s3 (s3 only for CDSE rows).")] = "https",
) -> None:
    """Download the row's items with stac-asset and print one Markdown result row per item."""
    spec = ROWS[row]
    version = importlib.metadata.version("stac-asset")

    typer.echo(RESULT_HEADER)
    try:
        assets = assets_for(row=row, granularity=granularity)
    except NotOfferedError as error:
        typer.echo(f"| {TOOL} | {version} | {granularity} | {transfer} | - | not offered: {error} | - | - | - | - |")
        return
    if transfer == "s3" and granularity == "product":
        # The CDSE whole-product asset has only an HTTPS (OData) href, no S3 alternate.
        typer.echo(
            f"| {TOOL} | {version} | product | S3 | - | not offered: product asset has no S3 href | - | - | - | - |"
        )
        return
    config = build_config(catalog_url=spec.catalog_url, assets=assets, transfer=transfer)
    max_concurrent = DEFAULT_MAX_CONCURRENT_DOWNLOADS
    if spec.catalog_url == CDSE_STAC_URL:
        max_concurrent = CDSE_MAX_CONCURRENT_DOWNLOADS

    for item in search_items(row):
        item_dir = out / item.id
        start = time.perf_counter()
        try:
            result, files, sidecar = download_item(
                item=item, assets=assets, item_dir=item_dir, config=config, max_concurrent=max_concurrent
            )
        except Exception as error:  # any failure is a spike result, not a crash
            result = redact(f"error: {type(error).__name__}: {error}")
            files = []
            sidecar = "no"
        wall_time_s = time.perf_counter() - start
        line = result_row(
            tool=TOOL,
            version=version,
            granularity=granularity,
            transfer=transfer.upper(),
            item_id=item.id,
            result=result,
            wall_time_s=wall_time_s,
            files=files,
            sidecar=sidecar,
        )
        typer.echo(line)


if __name__ == "__main__":
    typer.run(main)
