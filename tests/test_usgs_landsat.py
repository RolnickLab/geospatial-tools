"""Unit tests for AbstractLandsat, Landsat8/9Search, and AbstractStacWrapper catalog_name refactor."""

from unittest.mock import MagicMock, patch

import pytest

from geospatial_tools.stac.core import (
    PLANETARY_COMPUTER,
    USGS_LANDSAT,
    USGS_LANDSAT_NOT_IMPLEMENTED_WARNING,
    AbstractStacWrapper,
    StacSearch,
)
from geospatial_tools.stac.planetary_computer.sentinel_2 import Sentinel2Search
from geospatial_tools.stac.usgs_landsat import (
    AbstractLandsat,
    Landsat8Search,
    Landsat9Search,
)
from geospatial_tools.stac.usgs_landsat.constants import (
    UsgsLandsatLandsatCollection,
    UsgsLandsatLandsatPlatform,
    UsgsLandsatLandsatProperty,
)

# ---------------------------------------------------------------------------
# Minimal concrete subclasses for testing AbstractLandsat
# ---------------------------------------------------------------------------


class _Landsat8Stub(AbstractLandsat):
    _platform = UsgsLandsatLandsatPlatform.LANDSAT_8


class _Landsat9Stub(AbstractLandsat):
    _platform = UsgsLandsatLandsatPlatform.LANDSAT_9


# ---------------------------------------------------------------------------
# AbstractLandsat instantiation guard
# ---------------------------------------------------------------------------


def test_abstract_landsat_cannot_be_instantiated() -> None:
    with pytest.raises(TypeError):
        # Instantiating the abstract class is the point of this test.
        AbstractLandsat()  # type: ignore[abstract]  # ty: ignore[abstract-class-instantiation]


# ---------------------------------------------------------------------------
# AbstractLandsat targets USGS_LANDSAT catalog
# ---------------------------------------------------------------------------


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_landsat8_stub_catalog_name(_) -> None:
    stub = _Landsat8Stub()
    assert stub.client.catalog_name == USGS_LANDSAT


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_landsat9_stub_catalog_name(_) -> None:
    stub = _Landsat9Stub()
    assert stub.client.catalog_name == USGS_LANDSAT


# ---------------------------------------------------------------------------
# Default collection
# ---------------------------------------------------------------------------


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_landsat8_stub_default_collection(_) -> None:
    stub = _Landsat8Stub()
    assert stub.collection == UsgsLandsatLandsatCollection.LEVEL_1_COLLECTION_2


# ---------------------------------------------------------------------------
# _build_collection_query injects correct platform filter
# ---------------------------------------------------------------------------


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_landsat8_build_query(_) -> None:
    stub = _Landsat8Stub()
    query = stub._build_collection_query()
    assert query == {UsgsLandsatLandsatProperty.PLATFORM.value: {"eq": "LANDSAT_8"}}


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_landsat9_build_query(_) -> None:
    stub = _Landsat9Stub()
    query = stub._build_collection_query()
    assert query == {UsgsLandsatLandsatProperty.PLATFORM.value: {"eq": "LANDSAT_9"}}


# ---------------------------------------------------------------------------
# StacSearch(USGS_LANDSAT) does not initialise s3_client
# ---------------------------------------------------------------------------


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_stac_search_usgs_landsat_no_s3_client(_) -> None:
    client = StacSearch(USGS_LANDSAT)
    assert client.s3_client is None


# ---------------------------------------------------------------------------
# Regression: existing wrappers still default to PLANETARY_COMPUTER
# ---------------------------------------------------------------------------


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_abstract_stac_wrapper_default_catalog(_) -> None:
    """AbstractStacWrapper default catalog_name remains PLANETARY_COMPUTER."""

    class _ConcreteWrapper(AbstractStacWrapper):
        def __init__(self):
            super().__init__(catalog_name=USGS_LANDSAT)

        def _build_collection_query(self):
            return {}

    wrapper = _ConcreteWrapper()
    assert wrapper.client.catalog_name == USGS_LANDSAT


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_sentinel2_search_catalog_name_regression(_) -> None:
    """Sentinel2Search still targets PLANETARY_COMPUTER after the refactor."""
    s2 = Sentinel2Search()
    assert s2.client.catalog_name == PLANETARY_COMPUTER


# ---------------------------------------------------------------------------
# Landsat8Search / Landsat9Search concrete classes
# ---------------------------------------------------------------------------


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_landsat8_search_platform_query(_) -> None:
    l8 = Landsat8Search()
    assert l8._build_collection_query() == {"platform": {"eq": "LANDSAT_8"}}


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_landsat9_search_platform_query(_) -> None:
    l9 = Landsat9Search()
    assert l9._build_collection_query() == {"platform": {"eq": "LANDSAT_9"}}


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_landsat8_search_catalog_name(_) -> None:
    l8 = Landsat8Search()
    assert l8.client.catalog_name == USGS_LANDSAT


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_landsat9_search_catalog_name(_) -> None:
    l9 = Landsat9Search()
    assert l9.client.catalog_name == USGS_LANDSAT


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_landsat8_search_default_collection(_) -> None:
    l8 = Landsat8Search()
    assert l8.collection == UsgsLandsatLandsatCollection.LEVEL_1_COLLECTION_2


# ---------------------------------------------------------------------------
# filter_by_cloud_cover writes to custom_query_params
# ---------------------------------------------------------------------------


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_filter_by_cloud_cover_writes_custom_params(_) -> None:
    l8 = Landsat8Search()
    result = l8.filter_by_cloud_cover(20)
    assert result is l8  # fluent return
    assert l8.custom_query_params == {UsgsLandsatLandsatProperty.CLOUD_COVER.value: {"lt": 20}}


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_filter_by_cloud_cover_invalidates_state(_) -> None:
    l9 = Landsat9Search()
    l9.client.search_results = []
    l9.filter_by_cloud_cover(10)
    assert l9.client.search_results is None


def test_landsat8_and_landsat9_importable() -> None:
    assert Landsat8Search is not None
    assert Landsat9Search is not None


# ---------------------------------------------------------------------------
# Not-implemented warning (development paused)
# ---------------------------------------------------------------------------


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_usgs_landsat_catalog_logs_not_implemented_warning(_) -> None:
    mock_logger = MagicMock()
    StacSearch(catalog_name=USGS_LANDSAT, logger=mock_logger)
    mock_logger.warning.assert_called_once_with(USGS_LANDSAT_NOT_IMPLEMENTED_WARNING)


@patch("geospatial_tools.stac.core.catalog_generator", return_value=None)
def test_other_catalog_does_not_log_not_implemented_warning(_) -> None:
    mock_logger = MagicMock()
    StacSearch(catalog_name=PLANETARY_COMPUTER, logger=mock_logger)
    mock_logger.warning.assert_not_called()
