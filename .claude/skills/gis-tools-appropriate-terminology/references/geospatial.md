# Geospatial and Remote Sensing Terminology

Last checked against sources: not yet (written from memory, reviewed 2026-12-16).

## Coordinates and CRS
- **CRS** (coordinate reference system) is the umbrella term. **Projection** is the map
  projection part of a projected CRS; geographic CRSs (EPSG:4326) are not projections.
  `projection` holding an EPSG code is **Unclear/Wrong**: use `crs`.
- **reproject** (change CRS) vs **transform** (rasterio: affine pixel->CRS mapping) vs
  **resample** (change pixel grid/resolution). Keep them separate in names.
- **datum** (earth model, e.g. WGS84, NAD83), **EPSG code**, **WKT**, **PROJ string**.
- **lat/lon** (degrees, geographic) vs **x/y** (CRS units, often metres) vs **easting/northing**
  (projected). Axis order: EPSG:4326 is lat, lon officially; most libraries use lon, lat (x, y).
  Names like `coords` should say which.
- **bounds / bbox / extent:** `bbox` as `(minx, miny, maxx, maxy)` (STAC, shapely `bounds`).
  Document order when ambiguous.
- **geodesic** (on the ellipsoid) vs **planar/Euclidean** distance.

## Raster
- **raster**, **band** (one layer of a raster; spectral band for imagery), **pixel / cell**,
  **nodata** (one word in rasterio; `nodata` value), **mask** (boolean validity; GDAL mask band).
- **resolution / GSD / pixel size:** spatial resolution in CRS units per pixel (e.g. 10 m).
  Image size in pixels is `shape`/`width`/`height`, never `resolution`. Also spectral,
  temporal and radiometric resolution: qualify when ambiguous.
- **tile** (piece of a large raster or tiling scheme, e.g. MGRS tile, XYZ web tiles),
  **chip / patch** (ML input window). Pick one for ML inputs; prefer `chip` in remote sensing ML.
- **scene** (one acquisition footprint), **granule** (NASA/ESA product unit), **product**
  (processed deliverable, e.g. L2A), **asset** (STAC file), **item** (STAC record), **collection**.
- **mosaic** (spatial merge) vs **composite** (temporal or multi-image reduction, e.g. median
  composite) vs **stack** (aligned layers or time series).
- **COG**, **GeoTIFF**, **Zarr**, **VRT**: formats; use the proper names.
- **upsampling / downsampling** (pixel count) vs **downscaling** (climate: coarse to fine
  resolution, see `collisions.md`).

## Vector
- **feature** (geometry + attributes; OGC term), **geometry** (Point, LineString, Polygon,
  MultiPolygon, OGC names), **attribute** (field/column), **layer**, **feature collection**.
- **GeoDataFrame**, **GeoSeries**, **geometry column**.
- **spatial join** (by geometric relationship), **overlay** (intersect/union geometries),
  **dissolve** (merge by attribute), **buffer**, **clip**, **simplify**.
- **topology**, **valid geometry** (OGC simple features rules); `make_valid`.
- Formats: GeoParquet, GeoPackage, GeoJSON, FlatGeobuf, Shapefile.

## Remote sensing physics
- **DN** (digital number) -> **radiance** -> **TOA reflectance** (L1C) -> **surface reflectance /
  BOA** (L2A). A variable holding scaled integers is not `reflectance` until scale/offset is
  applied.
- **spectral index** (NDVI, NDWI, NBR: use the established acronym and formula; NDWI has two
  definitions: McFeeters 1996, green/NIR, open water; Gao 1996, NIR/SWIR, vegetation water, also
  called NDMI. Say which).
- **SAR:** backscatter, sigma0/gamma0, polarization (VV, VH), amplitude vs intensity, coherence,
  interferogram, ascending/descending orbit.
- **LiDAR:** point cloud, returns, DSM (surface) vs DTM/DEM (terrain), CHM (canopy height).
- **revisit time**, **swath**, **off-nadir angle**, **cloud cover**, **cloud mask**,
  **atmospheric correction**, **orthorectification**, **co-registration**.
- Product levels (L0 to L4) mean different things per agency; name the agency's level.

## Standards and libraries
- STAC: `Catalog`, `Collection`, `Item`, `Asset`, `properties`, `datetime`. STAC 1.1 core
  `bands` replaces `eo:bands` and `raster:bands`. Projection extension v2.0 `proj:code`
  (`"EPSG:32618"`) replaces `proj:epsg`, which v2.0 forbids (v1.2 has both). Check which
  versions the project's catalogs and tools (pystac, stackstac) use before flagging.
- OGC: WMS, WMTS, WFS, OGC API Features/Tiles; "simple features".
- rasterio: `dataset`, `profile`, `transform`, `crs`, `window`, `read`, `nodata`, `dtype`.
- geopandas: `GeoDataFrame`, `to_crs`, `sjoin`, `overlay`, `dissolve`, `total_bounds`.
- xarray/rioxarray: `rio.crs`, `rio.reproject`, dims `y`, `x`, `band`, `time`.
- Sensor names exactly: Sentinel-2 (not Sentinel2 in prose), Landsat 8/9, Sentinel-1, MODIS,
  PlanetScope, GEDI.
