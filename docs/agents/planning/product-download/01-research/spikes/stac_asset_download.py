"""
Download a spike row's items with stac-asset.

Run from the repo root with `uv run --with stac-asset`, see the README in this folder.
"""

import importlib.metadata
import time
from pathlib import Path
from typing import Annotated

import pystac
import typer
from common import RESULT_HEADER, ROWS, check_files, redact, result_row, search_items
from stac_asset import Config, blocking

TOOL = "stac-asset"


def download_item(item: pystac.Item, assets: list[str], item_dir: Path) -> tuple[str, list[Path], str]:
    """
    Download the item's assets into `item_dir` and write the item JSON with local hrefs.

    Returns:
        The result ("ok" or the reason it failed), the downloaded files, and whether a sidecar was written.
    """
    config = Config(include=assets)
    local_item = blocking.download_item(item=item, directory=item_dir, config=config)
    files = [Path(local_item.assets[key].href) for key in assets if key in local_item.assets]

    sidecars = list(item_dir.glob("*.json"))
    sidecar = "no"
    if sidecars:
        sidecar = f"yes ({sidecars[0].name})"

    result = check_files(files=files, expected_count=len(assets))
    return result, files, sidecar


def main(
    row: Annotated[str, typer.Option(help="Spike row key, e.g. R1.")] = "R1",
    out: Annotated[Path, typer.Option(help="Output directory.")] = Path("data/spikes/stac-asset"),
) -> None:
    """Download the row's items with stac-asset and print one Markdown result row per item."""
    spec = ROWS[row]
    version = importlib.metadata.version("stac-asset")
    assets = list(spec.assets)

    typer.echo(RESULT_HEADER)
    for item in search_items(row):
        item_dir = out / item.id
        start = time.perf_counter()
        try:
            result, files, sidecar = download_item(item=item, assets=assets, item_dir=item_dir)
        except Exception as error:  # any failure is a spike result, not a crash
            result = redact(f"error: {type(error).__name__}: {error}")
            files = []
            sidecar = "no"
        wall_time_s = time.perf_counter() - start
        line = result_row(
            tool=TOOL,
            version=version,
            granularity="asset",
            transfer="HTTPS",
            item_id=item.id,
            result=result,
            wall_time_s=wall_time_s,
            files=files,
            sidecar=sidecar,
        )
        typer.echo(line)


if __name__ == "__main__":
    typer.run(main)
