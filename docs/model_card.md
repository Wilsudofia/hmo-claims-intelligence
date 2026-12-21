# Model card: next-year member cost

## Purpose

Predicts a member's total claim cost for the coming year from their claims history at year end. It is intended to **prioritise** members for care management and to support pricing. It is not intended for decisions about an individual's eligibility, premiums or claims.

## Model

| | |
|---|---|
| Algorithm | Gradient boosting (`HistGradientBoostingRegressor`, Poisson loss, 300 iterations, learning rate 0.05) |
| Code | `src/train.py`, served by `app/api.py` |
| Training data | 4,794 member-years, feature years 2015–2019 (targets 2016–2020), Synthea synthetic data |
| Features (25) | Age, sex, visit counts by type, prenatal visits, cost this year and last year, 11 chronic-condition flags, number of chronic conditions, active medicines. Full list in `docs/data_dictionary.md` |
| Output | Predicted next-year cost (USD), plus `high_risk` = prediction ≥ $30,465 (the 90th percentile of predictions on the training data) |

## Evaluation

Time-based backtest: trained on feature years 2015–2018 and tested on 2019 → 2020 (972 members).

| Model | MAE | R² | Top-10% capture |
|---|---|---|---|
| **Gradient boosting (this model)** | **$12,843** | 0.68 | 52% |
| Random forest | $13,658 | 0.72 | 55% |
| Linear regression | $16,026 | 0.63 | 46% |
| Baseline: same as last year | $16,061 | 0.42 | 52% |

Top-10% capture is the share of members truly in the top 10% of 2020 cost that the model ranked in its own top 10%.

## Known limitations

- **Misses sudden events.** The largest errors are members whose cost jumps from near zero (acute events) and new pregnancies. Claims history alone can't see these coming, which is why top-10% capture is no better than the baseline.
- **Synthetic data.** The model has not been validated on real claims. Costs follow the US system as simulated by Synthea.
- **Survivorship.** Members who died before the end of the target year are excluded from training, which understates the cost of the sickest members.
- **Medication cost** is not part of the target. Encounter claim cost only.
- **Sex is a top feature**, most likely as a stand-in for pregnancy. Any real use should check for unfair differences in errors between men and women and between age groups.

## Monitoring (if deployed)

- Track MAE and top-10% capture each year against the "same as last year" baseline.
- Retrain yearly with `python src/train.py`. The model version (training date) and backtest metrics are exposed at `GET /health`.
- Check that the distribution of inputs, especially cost and visit counts, stays within the training range.
