---
name: gis-tools-geospatial
description: Vector/raster processing, CRS handling, satellite imagery and sensor selection, remote sensing preprocessing, geospatial ML, and scalable geospatial pipelines (geopandas, rasterio, xarray, STAC).
---

# Geospatial & Remote Sensing

## 1. Core Philosophy
- **CRS is Law:** Never assume a coordinate system. Explicitly check, define, and transform it.
- **Size First:** Estimate the decompressed size before choosing how to read (`raster.md`): eager under the memory threshold, lazy or windowed (Dask, `rasterio.windows`) above it.
- **Right Data Model:** Don't rasterize vectors or vectorize rasters unnecessarily.
- **Fit the Sensor to the Phenomenon:** Match spatial, temporal and spectral resolution to the target, and understand the sensor's physics before analyzing its data.

## 2. Engineering Preferences
- **Vector Data:** Prefer GeoParquet over Shapefiles. Use vectorized `geopandas` methods and spatial indexes.
- **Raster Data:** Output Cloud Optimized GeoTIFF (COG). Use windowed or chunked reads for rasters too large in memory once decompressed (threshold: `raster.md`).
- **Projections:** Never compute distance/area in a geographic CRS (WGS84); project first (`gdf.estimate_utm_crs()` for local work) or use geodesic methods. Details: `crs.md`.
- **Provenance:** Record STAC collection and item IDs (or the query and the date it ran) as the run's data version (`gis-tools-ml` skill, Data version).
- **Metadata:** When writing rasters, always copy or define `src.profile` and `transform`.
- **Show the pipeline:** When designing or debugging a pipeline, show it as a step list with CRS, resolution, nodata and dtype after each step, so a silent reprojection, resampling or cast is visible.
- **Sensor Selection:** Defaults: Vegetation → Sentinel-2 Red Edge; Deformation/Clouds → Sentinel-1 SAR; Biomass → LiDAR or L/P-band SAR; High-res Infrastructure → Maxar/Planet. Specs: `sensors.md`.
- **Preprocessing:** Prefer L2A Surface Reflectance over L1C TOA, except over water: aquatic applications use water-specific atmospheric correction (ACOLITE, C2RCC) from L1C (`applications.md`). Always mask clouds and shadows. Apply product scale/offset before computing indices (`processing.md`).
- **Machine Learning:** Chip large rasters, use spatial cross-validation, and report per-class IoU/F1 over global accuracy for imbalanced classes. The `gis-tools-ml` skill owns the full rules: remote sensing pitfalls, spatial splits, tiled inference.

## 3. Forbidden Patterns
- ❌ **Eager Loading Massive Data:** Reading a whole raster above the `raster.md` memory threshold.
- ❌ **Loops over Geometries:** Iterating over vector rows is slow; use vectorized operations.
- ❌ **Writing Shapefiles:** Use GeoParquet or GeoPackage instead. Exception: a partner or tool requires Shapefile; then write GeoPackage alongside.
- ❌ **Ignoring CRS:** Performing spatial analysis without aligning and verifying CRS.
- ❌ **Random Spatial Splits:** Random train/test splits on autocorrelated data when the model must work in new areas; use spatial block splits there. Match the split to the deployment question. Overlapping chips from one scene never span splits.
- ❌ **Using TOA for Multi-temporal Analysis:** Use Surface Reflectance (or water-specific correction over water) for time-series comparisons.

## 4. Deep-Dive References
- `crs.md`: CRS handling, EPSG, axis order, area/distance, vertical datums
- `raster.md`: I/O, COG, resampling, nodata, stacking
- `vector.md`: Formats, validity, spatial ops, large data
- `stack.md`: Library choices
- `sensors.md`: Sensor specs (Landsat, Sentinel, SAR, LiDAR, hyperspectral)
- `processing.md`: Surface reflectance, scale factors, indices, cloud masking
- `applications.md`: Application → data → method lookup
