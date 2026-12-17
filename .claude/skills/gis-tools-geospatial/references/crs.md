# Coordinate Reference Systems (CRS)

## Rules
1. **Never assume:** If data lacks a `.prj` or CRS metadata, do not guess. Ask the source.
2. **Common CRS:** Transform all layers to one CRS before spatial operations (intersection, distance, joins).
3. **Axis order:** EPSG:4326 is officially (lat, lon); most software expects (x, y) = (lon, lat). Use `pyproj.Transformer.from_crs(..., always_xy=True)`.

## Common EPSG Codes
| Code | Name | Unit | Usage |
| :--- | :--- | :--- | :--- |
| **4326** | WGS 84 | Degrees | Storage, GPS data. **Bad for analysis.** |
| **3857** | Web Mercator | Meters | Web map tiles only. **Bad for area/distance** (huge distortion at high latitudes). |
| **326xx / 327xx** | UTM zones (N/S) | Meters | Local analysis within one zone. |
| **5070** | NAD83 / Conus Albers | Meters | Equal-area, US. |
| **3035** | ETRS89 / LAEA Europe | Meters | Equal-area, Europe. |

## Area, Distance, Buffers
- **Area:** Equal-area CRS (Albers, LAEA), or geodesic `pyproj.Geod(ellps="WGS84").geometry_area_perimeter()`. Geodesic area is negative for clockwise exterior rings (Shapefile convention): orient rings first with `shapely.geometry.polygon.orient(geom)`.
- **Distance:** Local: UTM. Regional/global: geodesic `pyproj.Geod.inv()` (Karney, accurate everywhere). Haversine is spherical (~0.5% error); Vincenty can fail near antipodes.
- **Buffer:** Project to local UTM (`gdf.estimate_utm_crs()`), buffer in meters, project back.
- Data spanning several UTM zones: use a regional equal-area or custom projection, not one zone.

## Vertical Datums
- **Two kinds of height:** ellipsoidal (GEDI, ICESat-2, GNSS: above the WGS84 ellipsoid) vs orthometric (most DEMs: above a geoid such as EGM96 or EGM2008, or a national datum such as CGVD2013 or NAVD88). They differ by up to about 100 m depending on location.
- **Align before comparing:** Check the vertical datum of every height source and convert with PROJ geoid grids (e.g. compound CRS `EPSG:4326+3855` for EGM2008 heights) before differencing or validating heights.
