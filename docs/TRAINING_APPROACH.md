# Training Approach (Labeled + Unlabeled)

## What is implemented
- A harmonization pipeline converts mixed schemas into one 8-feature contract.
- Both labeled and unlabeled samples are included in a single master dataset.
- Semi-supervised training uses `SelfTrainingClassifier` with `RandomForestClassifier`.

## How unlabeled data is used
- Labeled rows keep class IDs `0..4`.
- Unlabeled rows are set to class ID `-1`.
- During self-training, the model pseudo-labels high-confidence unlabeled rows and re-trains iteratively.

## Class map
- `0`: benign
- `1`: flooding
- `2`: fuzzing
- `3`: replay
- `4`: pfcp_dos

## Outputs
- Model artifact: `models/champion/self_training_rf.joblib`
- Metrics report: `models/metrics.json`
- Harmonized dataset: `data/raw/master_dataset.parquet`
