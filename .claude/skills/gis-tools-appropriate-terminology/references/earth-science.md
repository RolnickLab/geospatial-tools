# Earth Science, Climate and Biodiversity Terminology

Last checked against sources: not yet (written from memory, reviewed 2026-12-16).

## Climate and weather
- **weather forecast** (initial-condition problem, days to weeks) vs **climate projection**
  (scenario-conditioned, decades) vs **prediction** (generic; "decadal/seasonal prediction" is
  initialized). A model output under an SSP is a projection, not a forecast.
- **scenario** (SSP1-2.6, SSP5-8.5; older RCP), **experiment** (CMIP: `historical`, `ssp245`,
  `piControl`), **member / realization** (`r1i1p1f1`), **ensemble** (set of members or models).
- **GCM / ESM** (global model), **RCM** (regional), **reanalysis** (ERA5, MERRA-2: model + obs
  assimilation; not observations), **observations / station data / gridded observations**.
- **downscaling** (coarse to fine; statistical vs dynamical), **bias correction / adjustment**
  (removing systematic model error; quantile mapping), **emulator** (cheap surrogate of a model).
- **anomaly** (departure from a climatology/baseline period; name the period, e.g. 1991-2020),
  **climatology** (long-term mean), **baseline period**, **trend**.
- **lead time** (forecast time ahead), **initialization / init time**, **valid time**, **horizon**.
- **extreme** (define the threshold: percentile, return period), **return period / return level**,
  **heatwave** (definition-dependent: cite it).
- **skill** (relative to a reference forecast; skill score) vs accuracy.

## CF conventions and xarray
- Variable names: use CF `standard_name` where one exists (`air_temperature`,
  `precipitation_flux`); short names follow the source (CMIP `tas`, `pr`, `tasmax`; ERA5 `t2m`,
  `tp`). Do not invent new short names for existing CMIP variables.
- `units` attribute in UDUNITS form (`K`, `kg m-2 s-1`); names or attrs must carry units.
- Dims/coords: `time`, `lat`/`lon` (or `latitude`/`longitude`: match the data source), `level`
  or `plev`, `member`/`realization`. Projected grids: `x`, `y`. Keep one spelling per project.
- **grid** (regular lat-lon, Gaussian, rotated pole, curvilinear), **grid cell**, **regridding**
  (climate word for resampling between grids; conservative vs bilinear).
- **calendar** (`standard`, `noleap`, `360_day`), **cftime**.
- Aggregations: `daily mean`, `monthly sum`; `tasmax` is daily max temperature, not max of
  anything.

## Hydrology and land surface (common in the same projects)
- **discharge / streamflow** (volume per time), **runoff** (depth per time), **catchment /
  watershed / basin** (pick one; "basin" often larger scale), **gauge / station**.
- **evapotranspiration** (ET, actual vs potential PET), **soil moisture** (volumetric, units m3/m3).
- **land cover** (physical surface) vs **land use** (human use). Often confused; **Wrong** if
  swapped in a class name.

## Biodiversity and ecology
- **taxon / taxa**, **species**, **taxonomic rank** (kingdom ... genus, species), **scientific
  name** (binomial, italic in prose), **common / vernacular name**, **synonym**, **accepted name**,
  **taxon key** (GBIF backbone). Class names should be taxa or explicit labels; do not mix ranks
  silently.
- **occurrence** (GBIF/Darwin Core record of an organism at a place and time), **observation**
  (iNaturalist), **detection** (sensor-based, e.g. camera trap or acoustic), **sighting**.
- **presence / absence / pseudo-absence / background points**: pseudo-absences are not absences.
- **abundance** (count or density), **richness** (number of species), **diversity**
  (alpha/beta/gamma; Shannon, Simpson: name the index), **occupancy** (probability site occupied,
  with imperfect detection), **detection probability**.
- **SDM / ENM / habitat suitability model:** output is "suitability" or "probability of
  occurrence/presence" depending on method; "distribution" only with that caveat.
- **range**, **range shift**, **niche**, **covariates / environmental predictors** (ecology word
  for features).
- **site**, **plot**, **transect**, **survey**, **sampling effort**, **deployment** (camera/audio
  recorder placement period).
- Darwin Core field names (`scientificName`, `decimalLatitude`, `eventDate`, `occurrenceID`,
  `basisOfRecord`) when exchanging occurrence data.
- Camera traps: **trigger**, **event / sequence** (burst of images), **empty** (no animal; not
  "negative"), **MegaDetector** classes (animal, person, vehicle).
- Bioacoustics: **recording**, **clip / segment / window**, **spectrogram** (mel, linear),
  **call / song / vocalization**, **soundscape**, **recorder / ARU** (autonomous recording unit).
