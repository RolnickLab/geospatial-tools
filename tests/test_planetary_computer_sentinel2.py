from unittest.mock import patch

import geopandas as gpd
import pytest

from geospatial_tools.stac.planetary_computer.sentinel_2 import BestProductsForFeatures, Sentinel2Search

MAX_CLOUD_COVER = 10
MAX_NODATA_PERCENTAGE = 5


@pytest.mark.integration
def test_sentinel2_search_integration():
    """Integration test for Sentinel-2 search on Planetary Computer."""
    searcher = Sentinel2Search(date_range="2023-06-01/2023-06-30", bbox=(-74.0, 45.4, -73.5, 45.7))
    searcher.filter_by_cloud_cover(MAX_CLOUD_COVER).filter_by_nodata_pixel_percentage(MAX_NODATA_PERCENTAGE)

    results = searcher.search()

    assert results is not None
    assert len(results) > 0
    for item in results:
        assert item.properties["eo:cloud_cover"] < MAX_CLOUD_COVER
        assert item.properties["s2:nodata_pixel_percentage"] < MAX_NODATA_PERCENTAGE


@pytest.mark.integration
def test_sentinel2_search_mgrs_integration():
    """Integration test for Sentinel-2 search using MGRS tile."""
    searcher = Sentinel2Search(date_range="2023-06-01/2023-06-07")
    searcher.filter_by_mgrs_tile("31UFS")

    results = searcher.search()

    assert results is not None
    assert len(results) > 0
    for item in results:
        assert item.properties["s2:mgrs_tile"] == "31UFS"


@pytest.mark.parametrize(
    ("init_values", "call_values", "expected"),
    [
        ({"max_cloud_cover": 10, "max_no_data_value": 20}, {}, (10, 20)),
        ({"max_cloud_cover": 10, "max_no_data_value": 20}, {"max_cloud_cover": 0, "max_no_data_value": 0}, (0, 0)),
    ],
)
def test_find_best_complete_products_thresholds(init_values, call_values, expected):
    """Instance thresholds apply by default; explicit arguments, including 0, override them."""
    tiling_grid = gpd.GeoDataFrame({"name": ["18TXR"]})
    best_products = BestProductsForFeatures(
        sentinel2_tiling_grid=tiling_grid,
        sentinel2_tiling_grid_column="name",
        vector_features=gpd.GeoDataFrame(),
        vector_features_column="s2_tiles",
        date_ranges=["2023-06-01/2023-06-30"],
        **init_values,
    )

    with patch(
        "geospatial_tools.stac.planetary_computer.sentinel_2.find_best_product_per_s2_tile",
        return_value=({}, [], []),
    ) as mock_search:
        best_products.find_best_complete_products(**call_values)

    search_kwargs = mock_search.call_args.kwargs
    assert (search_kwargs["max_cloud_cover"], search_kwargs["max_no_data_value"]) == expected


def test_tile_list_reads_configured_tiling_grid_column():
    tiling_grid = gpd.GeoDataFrame({"tile_name": ["18TXR", "18TXS"]})

    best_products = BestProductsForFeatures(
        sentinel2_tiling_grid=tiling_grid,
        sentinel2_tiling_grid_column="tile_name",
        vector_features=gpd.GeoDataFrame(),
        vector_features_column="s2_tiles",
    )

    assert best_products.sentinel2_tile_list == ["18TXR", "18TXS"]
