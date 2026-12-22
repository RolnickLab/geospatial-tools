"""
Download a spike row's items with the project's own download code (baseline).

Run from the repo root, see the README in this folder.
"""

import importlib.metadata
import logging
import time
from pathlib import Path
from typing import Annotated

import typer
from common import (
    CDSE_STAC_URL,
    PC_STAC_URL,
    RESULT_HEADER,
    ROWS,
    USGS_STAC_URL,
    NotOfferedError,
    assets_for,
    check_files,
    redact,
    result_row,
    search_items,
)

from geospatial_tools.stac.core import COPERNICUS, PLANETARY_COMPUTER, USGS_LANDSAT, StacSearch

TOOL = "baseline"
CATALOG_NAMES = {PC_STAC_URL: PLANETARY_COMPUTER, CDSE_STAC_URL: COPERNICUS, USGS_STAC_URL: USGS_LANDSAT}
TRANSFERS = {PLANETARY_COMPUTER: "HTTPS", COPERNICUS: "S3", USGS_LANDSAT: "HTTPS"}
PROJECT_LOGGER_PREFIX = "geospatial_tools"


class RedactQueryStrings(logging.Filter):
    """Strip URL query strings from project log messages: the baseline logs SAS-signed hrefs at INFO."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = ()
        return True


def redact_project_logs() -> None:
    """Attach the redacting filter to every handler of the project's per-module loggers."""
    log_filter = RedactQueryStrings()
    for name, logger in logging.Logger.manager.loggerDict.items():
        if not name.startswith(PROJECT_LOGGER_PREFIX):
            continue
        if not isinstance(logger, logging.Logger):
            continue
        for handler in logger.handlers:
            handler.addFilter(log_filter)


def download_item(
    client: StacSearch, collection: str, item_id: str, assets: list[str], out: Path
) -> tuple[str, list[Path]]:
    """
    Search one item by id through the public API, then download its assets.

    Returns:
        The result ("ok" or the reason it failed) and the downloaded files.
    """
    client.search(collections=collection, ids=[item_id])
    downloaded = client.download_search_results(bands=assets, base_directory=out)
    files = [sub_item.filename for asset in downloaded for sub_item in asset]

    result = check_files(files=files, expected_count=len(assets))
    return result, files


def main(
    row: Annotated[str, typer.Option(help="Spike row key, e.g. R1.")] = "R1",
    out: Annotated[Path, typer.Option(help="Output directory.")] = Path("data/spikes/baseline"),
    granularity: Annotated[str, typer.Option(help="asset or product.")] = "asset",
) -> None:
    """Download the row's items with `StacSearch` and print one Markdown result row per item."""
    spec = ROWS[row]
    catalog_name = CATALOG_NAMES[spec.catalog_url]
    version = importlib.metadata.version("geospatial-tools")
    client = StacSearch(catalog_name)
    redact_project_logs()

    typer.echo(RESULT_HEADER)
    try:
        assets = assets_for(row=row, granularity=granularity)
    except NotOfferedError as error:
        typer.echo(f"| {TOOL} | {version} | {granularity} | - | - | not offered: {error} | - | - | - | - |")
        return
    for item in search_items(row):
        start = time.perf_counter()
        try:
            result, files = download_item(
                client=client, collection=spec.collection, item_id=item.id, assets=assets, out=out
            )
        except Exception as error:  # any failure is a spike result, not a crash
            result = redact(f"error: {type(error).__name__}: {error}")
            files = []
        wall_time_s = time.perf_counter() - start
        line = result_row(
            tool=TOOL,
            version=version,
            granularity=granularity,
            transfer=TRANSFERS[catalog_name],
            item_id=item.id,
            result=result,
            wall_time_s=wall_time_s,
            files=files,
            sidecar="no",
        )
        typer.echo(line)


if __name__ == "__main__":
    typer.run(main)
