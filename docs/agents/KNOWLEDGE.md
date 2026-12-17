# Project Knowledge Base

## STAC Catalogs

- **Planetary Computer (PC):** Primary data source. Uses `planetary-computer` library for `sign_inplace` modifier.
- **Copernicus Data Space Ecosystem (CDSE):** Added in Feb 2026.
    - STAC API: `https://catalogue.dataspace.copernicus.eu/stac`
    - Auth: OIDC Bearer token required for asset downloads.
    - Collection IDs: `sentinel-2-l2a`, `sentinel-1-slc`, etc.
    - Implementation: `src/geospatial_tools/stac/copernicus/auth.py` and `src/geospatial_tools/stac/copernicus/constants.py`

## Known Issues & Fixes

- **stac.py Bug (Fixed):** `CATALOG_NAME_LIST` was incorrectly initialized from a string (`frozenset("abc")` -> `{'a', 'b', 'c'}`). Fixed to use a list (`frozenset(["abc"])`).

### Open: `StacSearch` (`stac/core.py`), found 2026-12-16

Reproduced offline with a fake catalog and real `pystac.Item` objects (pystac-client 0.9.0, pystac 1.14.3):

- **Stale ranking after a new search.** `search()` and `search_for_date_ranges()` overwrite `search_results` only. `cloud_cover_sorted_results` and `filtered_results` keep the previous search's items, and `_generate_best_results()` prefers `filtered_results`, so the `download_*` methods can download items from the old search. `AbstractStacWrapper._invalidate_state()` clears only `search_results` and `downloaded_search_assets`. Workaround: one `StacSearch` per search.
- **Duplicates after a retry in `search_for_date_ranges()`.** `results` is created before the retry loop, and each retry restarts from the first date range without clearing it. An `APIError` on the second of two ranges gives `[A, B, A, B, C, D]`.
- **Null cloud cover crashes the sort.** `sort_results_by_cloud_coverage()` uses `.get("eo:cloud_cover", float("inf"))`, which covers a missing key but not `"eo:cloud_cover": null`: `TypeError: '<' not supported between instances of 'NoneType' and 'int'`.
- **`download_best_cloud_cover_result()` ignores its arguments after a sorted download.** If `downloaded_cloud_cover_sorted_assets` is set, it returns that list's first element without checking `bands` or `base_directory`.
- **An empty filter result falls back to the unfiltered list.** `_generate_best_results()` tests `if self.filtered_results:`, which treats `[]` like "never filtered". When every item fails `filter_no_data()`, the `download_*` methods download items that failed the filter, with no warning. `sentinel_2_complete_tile_search()` guards against this by checking the filtered list itself.
- **One failed HTTP band download aborts the whole batch.** `geospatial_tools.utils.download_url()` re-raises on failure, so the exception escapes `_download_results()`: items already downloaded are not returned and the result slot stays `None`.
- **Missing nodata property passes `filter_no_data()`.** The default is `0`, so items without the property are kept silently. Check the property name for each collection.
- **Band names can shift on merge.** `Asset.bands` holds the requested bands, not the downloaded ones, and `raster.merge_raster_bands` names bands by position. A band missing from an item mislabels every later band in the merged file.

From code reading only, not reproduced:

- **Failed S3 downloads are silent.** `stac.utils.download_url_s3()` catches every exception and returns `None`, so a missing Copernicus band leaves only a log line, the opposite of the HTTP contract above.
- **`first_x_num_of_items=0` downloads everything** in `download_sorted_by_cloud_cover_search_results()`, because `0` is falsy.
- **Copernicus token fetched per item and unused.** `_download_assets()` requests a token for every item, but the `"s3"` branch of `download_stac_asset()` never passes `headers`; S3 downloads authenticate with the AWS keys from the environment.

## Makefile

The project uses a makefile. Use 'make targets' to discover the targets.

## QA

- Use 'make precommit', 'make check-lint', 'make mypy' and 'make test' to validate code.

## Sentinel-1 (SAR)

- **`sar:polarizations` needs `eq` with the exact array on Planetary Computer.** The PC STAC API does not support
    `contains` on array properties (it returns an Internal Server Error). `eq` matches only items whose list is exactly the one given:
    `{"sar:polarizations": {"eq": ["VV", "VH"]}}`. See `Sentinel1Search` in `stac/planetary_computer/sentinel_1.py`.
- **Asset keys and property values use different cases; never substitute one for the other.**
    `PlanetaryComputerS1Band.VV == "vv"` (lowercase) is the asset key in `item.assets["vv"]`.
    `PlanetaryComputerS1Polarization.VV == "VV"` (uppercase) is the STAC property value used in queries.
    The wrong one silently returns empty results or causes missing-asset errors.
- **`abc.ABC` alone does not prevent direct instantiation; an `@abstractmethod` is required.** `AbstractStacWrapper`
    (`stac/core.py`) declares `_build_collection_query()` abstract so that instantiating it raises `TypeError`. An ABC
    subclass with no abstract method is fully instantiable.
- **Planetary Computer S1 collections.** Standard GRD is `sentinel-1-grd` (`PlanetaryComputerS1Collection.GRD`).
    RTC (Radiometric Terrain Corrected) is the separate `sentinel-1-rtc` collection, not covered by the current S1
    client. SLC is not available on Planetary Computer.
