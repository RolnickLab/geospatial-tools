# Cross-Domain Collisions

Last checked against sources: not yet (written from memory, reviewed 2026-12-16).

Words that mean different things across the domains in these projects. When two of the domains
are present, a bare use of these words is at least **Unclear**: qualify the name or pick the
alternative.

| Term | Meanings | Disambiguate with |
|------|----------|-------------------|
| feature | ML input variable; GIS geometry+attributes (OGC) | `feature`/`predictor` (ML) vs `geometry`, `polygon`, `record` (GIS) |
| band | spectral band; raster layer; frequency band (audio) | `spectral_band`, `layer`, `freq_band` |
| channel | tensor dim C; spectral band once stacked; audio channel | `channel` only for tensor dims; map to band names in config |
| resolution | spatial (m/px), spectral, temporal, radiometric; image size (px) | `gsd_m`, `pixel_size_m`, `time_step`; `shape` for size |
| scale | map scale (1:50k, "large scale" = zoomed in); spatial extent ("large-scale" = broad); scale factor (DN -> reflectance); ML rescaling | `scale_factor`, `extent`, `spatial_scale` |
| projection | map projection; climate projection; linear projection layer (ML) | `crs`, `climate_projection`, `proj_layer` |
| transform | affine geotransform; data/augmentation transform; Fourier/wavelet | `geotransform`/`affine`, `augmentation`, `fft` |
| bias | climate model systematic error; ML bias term; statistical estimator bias; sampling bias | `model_bias`, `bias_term`, `sampling_bias` |
| ensemble | climate members/models; ML model ensemble | `climate_ensemble`/`members`, `model_ensemble` |
| model | ML model; climate/physical model; data model (pydantic/ORM) | `net`/`classifier`, `gcm`/`simulator`, `schema`/`record` |
| prediction / forecast / projection | ML output; time-ahead initialized forecast; scenario-driven projection | see `earth-science.md` |
| validation | ML tuning split; model validation against obs (evaluation); input validation (software) | `val` split; `evaluation`; `validate_input` |
| anomaly | climate departure from climatology; ML outlier | `climate_anomaly`; `outlier`, `anomaly_score` |
| sample | ML example; statistical draw; field sample (physical specimen); audio sample (one value) | `example`, `draw`, `specimen`, `audio_sample` (`frame`/`window` only for a group of samples) |
| observation | ecology/stats record; RL observation; in-situ measurement vs model output | `occurrence`, `obs` (RL), `in_situ` |
| detection | object detection (boxes); species detection (presence in a recording/image); change detection | `object_detection`, `species_detection`, `change_detection` |
| class | ML class label; taxonomic rank Class; Python class; land cover class | `label`/`category`, `taxon_class`, `lc_class` |
| label | ML target; map label (text on map); taxonomic label | `target`, `annotation`, `taxon` |
| ground truth | reference labels; field-collected in-situ data | `reference_labels`, `field_data` |
| tile | ML input window; tiling scheme tile (MGRS, XYZ); storage chunk | `chip`, `mgrs_tile`, `chunk` |
| grid | raster pixel grid; climate model grid; hyperparameter grid search | `pixel_grid`, `model_grid`, `param_grid` |
| regridding / resampling / interpolation | climate grid change; raster pixel change; statistical resampling (bootstrap); value interpolation | match to operation; `bootstrap` for stats |
| normalization | ML input rescaling; DB normalization; spectral normalization (indices) | `standardize`, `minmax_scale`, `normalized_difference` |
| downscaling / upsampling | climate coarse->fine (more detail); image upsampling (more pixels) | name the climate sense `downscale`; image sense `upsample` |
| domain | ML domain (data distribution); spatial domain (region); climate model domain | `data_domain`, `region`/`aoi`, `model_domain` |
| range | species range; value range; radar range | `species_range`, `value_range`, `slant_range` |
| precision | classification metric; numeric dtype precision; measurement precision | `precision_score`, `dtype`, `measurement_precision` |
| inference | running a model; statistical inference | `predict`/`run_inference`, `statistical_inference` |
| site | ecological study site; web site; deployment location | `study_site`, `station`, `deployment` |
| run | training run; climate model run; pipeline run | `train_run`, `simulation`, `pipeline_run` |
