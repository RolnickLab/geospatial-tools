# ML and Deep Learning Terminology

Last checked against sources: not yet (written from memory, reviewed 2026-12-16).

## Data and splits
- **sample / example / instance:** one input unit. Pick one per project. "Observation" is the
  stats/ecology word; fine in those contexts.
- **feature:** model input variable (column or channel). Not the GIS "feature" (see
  `collisions.md`).
- **label / target / ground truth:** `label` for classification, `target` for regression or
  generic; "ground truth" only for reference data of known quality (often it is a reference
  dataset with its own errors: say "reference labels" then).
- **train / validation / test:** validation tunes and selects; test reports once. Calling the
  tuning split "test" is a **Wrong** finding. Holdout sets for OOD evaluation: name them by what
  they hold out (`test_unseen_sites`, `test_2023`).
- **fold** (cross-validation partition), **split** (partition of data), **subset** (any part).
- **batch** (samples per step), **mini-batch** (same in DL), **epoch** (pass over the training set),
  **step / iteration** (one optimizer update). `epoch` used for a fixed number of steps is
  misleading; call it `eval_interval` or similar.
- **augmentation** (train-time stochastic transform) vs **preprocessing** (deterministic, all
  splits) vs **transform** (generic, torchvision usage).
- **normalization** (rescale inputs; say which: min-max, z-score/standardization) vs
  **batch/layer norm** (layers) vs database normalization.

## Model and training
- **model** (architecture + weights), **architecture** (structure only), **weights / parameters**
  (learned values), **hyperparameters** (set before training), **checkpoint** (saved training
  state: weights + optimizer + step), **state dict** (PyTorch weight mapping).
- **backbone / encoder** (feature extractor), **head / decoder** (task-specific output part),
  **neck** (detection: between backbone and head).
- **pretrained**, **fine-tuned** (all or most weights updated), **linear probe** (frozen backbone,
  train a linear head), **frozen**, **foundation model** (large, broad pretraining; do not apply to
  any pretrained ResNet).
- **embedding / representation / latent:** `embedding` for vectors from an encoder used
  downstream; `latent` for generative model spaces.
- **logits** (pre-softmax scores), **probabilities** (post-softmax/sigmoid), **scores** (generic,
  uncalibrated), **predictions** (final decisions). A variable named `probs` holding logits is
  **Wrong**.
- **loss** (optimized, per batch) vs **metric** (reported) vs **objective**. Do not call a metric a
  loss.
- **inference** (running a trained model), **prediction** (its output). "Inference" also means
  statistical inference; in stats-heavy projects, prefer "prediction" for model runs.
- **calibration** (probabilities match frequencies), **uncertainty** (aleatoric vs epistemic),
  **confidence** (often an uncalibrated max probability: say so).

## Evaluation
- Name the metric exactly: `macro_f1`, `micro_f1`, `balanced_accuracy`, `mAP@0.5`, `mIoU`,
  `top5_accuracy`, `rmse`, `mae`, `crps`. `accuracy` holding anything else is **Wrong**.
- **precision / recall** (classification) vs **precision** (numeric dtype) vs measurement precision.
- **baseline** (reference method to beat), **ablation** (remove a component), **benchmark**
  (standard task + data + metric).
- **OOD / distribution shift / domain shift / covariate shift / label shift / concept drift**: each
  is specific; "drift" for production change over time, "shift" for train/test mismatch.
- **open-set** (unknown classes at test) vs **OOD** (any shift) vs **novelty / anomaly detection**.
- **zero-shot / few-shot:** about labelled examples of the target classes, not about training size.

## Library conventions
- sklearn: `fit`, `predict`, `predict_proba`, `transform`, `fit_transform`, `score`; estimators,
  transformers, pipelines; `X` (features), `y` (targets); `n_samples`, `n_features`.
- PyTorch: `Dataset.__getitem__`, `DataLoader`, `nn.Module.forward`, `state_dict`, `optimizer`,
  `scheduler`, `criterion` (loss module); tensors `(N, C, H, W)`.
- Lightning: `LightningModule`, `LightningDataModule`, `training_step`, `validation_step`,
  `Trainer`, `callbacks`.
- Hugging Face: `model`, `tokenizer`/`processor`, `config`, `from_pretrained`, `pipeline`.
- Hydra/OmegaConf: `config group`, `defaults`, `override`, `multirun`/`sweep`.
- Tracking (W&B, MLflow): `run`, `experiment`/`project`, `artifact`, `sweep`.

## Domains within ML
- Computer vision: **classification** (one label per image), **detection** (boxes),
  **semantic segmentation** (class per pixel), **instance segmentation** (per object),
  **panoptic** (both). Do not call pixel-wise classification "detection".
- Time series: **forecast horizon**, **lead time**, **lookback/context window**, **nowcast**.
- Generative: **diffusion**, **denoising steps**, **sampler**, **guidance**; "generate" vs "sample".
- Graph ML: **node**, **edge**, **graph-level**, **message passing**.
