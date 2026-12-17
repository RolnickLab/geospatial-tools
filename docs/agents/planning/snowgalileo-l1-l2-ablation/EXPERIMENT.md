# Experiment: Landsat L1 (TOA) vs L2 (SR) Inputs for Snow Cover Mapping

Status: Draft, for review. Scope: cheap baseline ablation to decide whether
fine-tuning SnowGalileo on Landsat Collection 2 Level-2 surface reflectance is
worthwhile, or whether Level-1 TOA is a hard requirement.

## 1. Background

SnowGalileo (egusphere-2026-3833) maps daily fractional snow cover (FSC) at
100 m by fusing Sentinel-1, Sentinel-2, Landsat, Sentinel-3, MODIS, and VIIRS.
It currently consumes Landsat 8/9 **Level-1** data (TOA), which requires USGS
M2M credentials (account plus a token that rotates every ~2 weeks) for bulk
download. Collection 2 **Level-2** SR is free and anonymous on Earth Search and
Planetary Computer.

Arguments for L1 in the current design:

1. **Pretraining match.** Galileo (Tseng et al. 2025) was pretrained on TOA-like
    inputs; fine-tuning on SR shifts the input distribution the encoder saw.
2. **Atmospheric correction (AC) weak spots.** C2 L2 uses LaSRC, whose aerosol
    retrieval relies on dark targets. It is least reliable over bright snow,
    complex terrain, and near cloud edges, which is the model's target regime.
    L2 QA (Fmask-based) also misflags snow as cloud. Filtering on L2 QA induces
    selection bias toward dark, clear scenes; not filtering leaves corrupted
    cloud-edge pixels.
3. **Label calibration.** Target FSC derives from the MODIS NDSI-to-FSCA
    relation (Painter et al. 2009), calibrated on TOA reflectance.
4. **Band coverage.** L2 SR drops bands 1 and 9 (coastal, cirrus) and ships
    thermal as temperature, not radiance.
5. **Cloud simulation.** If synthetic clouds (Czerkawski et al. 2023) are
    applied to TOA scenes, applying them to SR is physically inconsistent.

None of 2 to 5 proves L2 is unusable. They predict where L2 should lose if it
loses. This experiment measures it.

## 2. Research questions and hypotheses

**RQ:** Does L2 SR degrade snow prediction accuracy relative to L1 TOA, and if
so, where?

- **H1 (overall parity):** On the paper's baselines, L2 achieves RMSE within a
    pre-registered margin (delta \<= 0.01 FSC) of L1 overall on clear scenes.
- **H2 (localized degradation):** L2 degrades specifically near cloud edges, in
    low L2-QA classes, and on high-albedo pixels.
- **H0 (no practical difference):** H1 holds and H2 shows no significant
    strata-level effect; L2 is viable and the remaining barrier is pretraining
    compatibility (a compute-budget decision, not a data one).

## 3. Gate check (do this first, before any compute)

Confirm what the model actually consumes today:

- Galileo pretraining input level (TOA vs SR) for each sensor.
- SnowGalileo Sentinel-2 branch: L1C (TOA) or L2A (SR)?

If the S2 branch already uses L2A while Landsat uses L1, the cross-sensor
consistency argument for L1 weakens substantially and the L2 case strengthens.
Record the answer here before running anything.

- Galileo input level: \_\_\_\_\_\_
- SnowGalileo S2 level: \_\_\_\_\_\_

## 4. Data

- **Scenes:** Landsat 8/9 Collection 2 L1TP and the matching L2 SP pairs,
    same path/row, full overlap by construction (same acquisitions).
- **Regions:** Canadian Rockies and Swiss Alps, matching the paper.
- **Period:** At least one full snow season (Oct to Jun).
- **Unit:** 1 km x 1 km tiles at 30 m, matching the paper's tile setup; reuse
    the team's existing tile pipeline and FSCA labels where possible.
- **Volume:** 300 to 500 labeled tiles per region, stratified so that ~30% of
    tiles contain cloud or cloud-edge contamination (Landsat QA + visual check).
- **Cloud regime:** Run with real clouds only. Synthetic clouds are out of
    scope for this ablation; it compares input representations, not cloud
    robustness.

## 5. Arms

| Arm | Input                             | Pixel handling                        |
| --- | --------------------------------- | ------------------------------------- |
| A   | L1 DN rescaled to TOA reflectance | No L2 QA filtering                    |
| B   | L2 SR as delivered                | No QA filtering                       |
| C   | L2 SR as delivered                | QA_PIXEL cloud/shadow/cirrus-filtered |

Notes:

- Arm A vs B is the apples-to-apples representation test. Arm C tests whether
    QA filtering rescues B and, separately, quantifies its selection bias (report
    fraction and label distribution of dropped pixels).
- Use identical band sets where they overlap (L2A-equivalent bands: blue,
    green, red, NIR, SWIR1, SWIR2, plus thermal where available). Report the
    A-with-all-11-bands variant separately so band-1/band-9 contribution is
    visible rather than confounded.
- Include an NDSI-derived feature in all arms so index-based degradation is
    isolated.

## 6. Models and evaluation

- **Models:** The paper's baselines (RF, SVR, MLP) only. No transformer in
    this ablation; the decision is about the input representation.
- **Split:** Spatial blocks, train on one region, evaluate on the other, plus
    held-out blocks within-region. No train/val tile overlap; labels share MODIS
    parents so adjacent tiles leak.
- **Metrics:** RMSE and MAE on FSC.
- **Strata (the actual payload of the experiment):**
    - clear vs distance-to-cloud bins (>5, 2 to 5, 1 to 2, \<2 scene pixels);
    - L2 QA_PIXEL class (clear, cloud-adjacent, snow-flagged-as-cloud);
    - surface albedo terciles from the green band;
    - elevation bands (valley, slope, ridge).

## 7. Decision criteria (pre-registered)

- **Adopt L2 pipeline as viable** if: overall delta RMSE (B - A) \<= 0.01 and no
    cloud-edge or low-QA stratum shows delta RMSE worse than 0.02 with
    non-overlapping bootstrap CIs (paired bootstrap over tiles, 1000 resamples).
- **Keep L1** if: any target-regime stratum (cloud-adjacent, high-albedo) shows
    consistent degradation above that threshold.
- **Inconclusive** if margins are inside noise: report and move on; do not
    escalate to a transformer run without new evidence.

If viable, the remaining question is pretraining compatibility, decided on
compute budget: (a) fine-tune on SR with a retrained input stem, or (b) stay on
TOA. That follow-up is out of scope here.

## 8. Risks and confounders

- **Label bias:** FSCA labels are TOA-calibrated, which may bias evaluation
    against SR. Mitigation: report per-label-quality strata; if L2 loses mostly
    on high-aerosol scenes, label bias and AC error are confounded and both point
    to keeping TOA anyway.
- **QA asymmetry:** L1 arm uses no QA filtering; consider an L1+Fmask variant
    (D) if time allows, to make pixel handling symmetric.
- **Reprocessing drift:** Pin Collection 2 processing dates for L1 and L2;
    do not mix CR levels across arms.
- **Cost reality:** L2 arms need no credentials; L1 arm needs the M2M token or
    the requester-pays `usgs-landsat` S3 bucket. Budget token refresh into data
    prep.

## 9. Effort estimate

- Data prep (pairs, tiles, labels): 3 to 5 days, mostly pipeline reuse.
- Baselines + analysis: 1 to 2 days.
- Write-up: 1 day. Roughly one focused week for one person.

## 10. Deliverable

Short report: per-stratum RMSE table with paired CIs, one figure per strata
type, and a recommendation keyed to the criteria in section 7. Suitable as a
supplementary note or a rebuttal-ready methods paragraph.
