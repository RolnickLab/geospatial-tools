"""
Download a spike row's items with eodag.

Run from the repo root with `uv run --with eodag --env-file .env`, see the README in this folder.

PC items go through `EOProduct.from_pystac` (eodag recognizes them). CDSE STAC items are not recognized by `from_pystac`
(it falls back to a generic provider with AWS auth), so CDSE rows are found again by id through eodag's own search on
the `cop_dataspace` / `cop_dataspace_s3` providers. `--provider usgs` finds Landsat rows by id on USGS M2M instead.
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
from eodag import EODataAccessGateway
from eodag.api.product import EOProduct

TOOL = "eodag"
# eodag collection ids for rows searched through eodag itself (CDSE).
EODAG_COLLECTIONS = {"R4": "S2_MSI_L1C", "R5": "S2_MSI_L2A", "R8": "S3_EFR"}
CDSE_PROVIDERS = {"https": "cop_dataspace", "s3": "cop_dataspace_s3"}
# eodag collection ids on its `usgs` provider (M2M; downloads the product bundle only).
USGS_COLLECTIONS = {"R6": "LANDSAT_C2L1"}
# eodag renames asset keys on import (e.g. PC "vv" -> "VV", Landsat and Sentinel-3 keys -> file names, CDSE
# "B04_10m" -> "B04"), so the row's STAC keys are mapped to eodag regex fragments here.
EODAG_ASSET_PATTERNS = {
    "R1": ("B04", "B08"),
    "R2": ("VV", "VH"),
    "R3": (r".*_SR_B4\.TIF", r".*_SR_B5\.TIF"),
    "R4": ("B04", "B08"),
    "R5": ("B04", "B08"),
    "R6": (r"B4\.TIF", r"B5\.TIF"),
    "R7": (r"chl_nn\.nc", r"iwv\.nc"),
    "R8": (r"Oa08_radiance\.nc", r"Oa17_radiance\.nc"),
}
# eodag reads credentials from EODAG__<PROVIDER>__AUTH__CREDENTIALS__<KEY>; reuse the project's variable names.
EODAG_CREDENTIALS = {
    "EODAG__COP_DATASPACE__AUTH__CREDENTIALS__USERNAME": "COPERNICUS_USERNAME",
    "EODAG__COP_DATASPACE__AUTH__CREDENTIALS__PASSWORD": "COPERNICUS_PASSWORD",
    "EODAG__COP_DATASPACE_S3__AUTH__CREDENTIALS__AWS_ACCESS_KEY_ID": "AWS_ACCESS_KEY_ID",
    "EODAG__COP_DATASPACE_S3__AUTH__CREDENTIALS__AWS_SECRET_ACCESS_KEY": "AWS_SECRET_ACCESS_KEY",
    # The `usgs` package behind eodag sends this "password" to M2M `login-token`, so it takes the application token.
    "EODAG__USGS__API__CREDENTIALS__USERNAME": "USGS_USERNAME",
    "EODAG__USGS__API__CREDENTIALS__PASSWORD": "USGS_TOKEN",
}


def set_eodag_credentials() -> None:
    """Copy the project's credential variables to the names eodag reads, without overriding explicit ones."""
    for eodag_name, project_name in EODAG_CREDENTIALS.items():
        value = os.environ.get(project_name)
        if value is None:
            continue
        os.environ.setdefault(eodag_name, value)


def to_product(
    dag: EODataAccessGateway, item: pystac.Item, row: str, transfer: str, provider: str | None
) -> tuple[EOProduct, str]:
    """
    Turn a pystac item into an eodag product.

    Returns:
        The product and how it was obtained ("from_pystac" or "eodag search by id").
    """
    if provider == "usgs":
        usgs_results = dag.search(id=item.id, provider=provider, collection=USGS_COLLECTIONS[row])
        if len(usgs_results) == 0:
            raise LookupError(f"eodag usgs search by id found nothing for {item.id}")
        usgs_product = usgs_results[0]
        return usgs_product, "eodag usgs search by id"
    # eodag has no CDSE Landsat collection (R6), so that row can only go through the generic STAC provider.
    if ROWS[row].catalog_url != CDSE_STAC_URL or row not in EODAG_COLLECTIONS:
        product = EOProduct.from_pystac(item, dag=dag)
        return product, "from_pystac"
    results = dag.search(id=item.id, provider=CDSE_PROVIDERS[transfer], collection=EODAG_COLLECTIONS[row])
    if len(results) == 0:
        raise LookupError(f"eodag search by id found nothing for {item.id}")
    product = results[0]
    return product, "eodag search by id"


def download_product(product: EOProduct, granularity: str, patterns: list[str], item_dir: Path) -> list[Path]:
    """Download the whole product, or the assets matching `patterns`, and return the files on disk."""
    if granularity == "product":
        location = product.download(output_dir=str(item_dir))
        files = files_under(Path(location))
        return files
    # One call with an anchored regex: separate per-asset calls lay files out inconsistently (first file at the
    # product root, later ones under a copy of the remote path).
    asset_pattern = f"^({'|'.join(patterns)})$"
    location = product.download(output_dir=str(item_dir), asset=asset_pattern)
    files = files_under(Path(location))
    return files


def main(
    row: Annotated[str, typer.Option(help="Spike row key, e.g. R1.")] = "R1",
    out: Annotated[Path, typer.Option(help="Output directory.")] = Path("data/spikes/eodag"),
    granularity: Annotated[str, typer.Option(help="asset or product.")] = "asset",
    transfer: Annotated[str, typer.Option(help="https or s3 (s3 only for CDSE rows).")] = "https",
    provider: Annotated[str | None, typer.Option(help="usgs: find Landsat rows on USGS M2M.")] = None,
) -> None:
    """Download the row's items with eodag and print one Markdown result row per item."""
    version = importlib.metadata.version("eodag")
    set_eodag_credentials()
    dag = EODataAccessGateway()

    typer.echo(RESULT_HEADER)
    assets = list(ROWS[row].assets)
    patterns = list(EODAG_ASSET_PATTERNS[row])
    if granularity == "product":
        try:
            assets = assets_for(row=row, granularity=granularity)
        except NotOfferedError as error:
            typer.echo(f"| {TOOL} | {version} | product | {transfer} | - | not offered: {error} | - | - | - | - |")
            return

    for item in search_items(row):
        item_dir = out / item.id
        start = time.perf_counter()
        how = "-"
        try:
            product, how = to_product(dag=dag, item=item, row=row, transfer=transfer, provider=provider)
            files = download_product(product=product, granularity=granularity, patterns=patterns, item_dir=item_dir)
            result = check_files(files=files, expected_count=len(assets))
            if granularity == "asset" and len(product.assets) == 0:
                # cop_dataspace products have no assets: eodag ignores the asset filter and fetches everything.
                result = f"{result}, whole product downloaded (no assets to filter)"
        except Exception as error:  # any failure is a spike result, not a crash
            result = redact(f"error: {type(error).__name__}: {error}")
            files = []
        wall_time_s = time.perf_counter() - start
        line = result_row(
            tool=TOOL,
            version=version,
            granularity=granularity,
            transfer=transfer.upper(),
            item_id=item.id,
            result=f"{result} ({how})",
            wall_time_s=wall_time_s,
            files=files,
            sidecar="no",
        )
        typer.echo(line)


if __name__ == "__main__":
    typer.run(main)
