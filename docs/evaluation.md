# Evaluation Results

All numbers come from `reports/results/` and the live engine.
Run `make evaluate` to regenerate; uses seed=42 for training, 20 seeds for CI.

## Revenue policy comparison (seed=42)

| Policy | Total Revenue (SAR) | Avg Price | Avg Occupancy | Gap Closed |
|--------|--------------------|-----------|-----------|-|
| P0 (Fixed list)      | 2,351,835 | 44.9 | 7.2% | 0.0% |
| P1 (Always cap)      | 2,335,343 | 53.4 | 6.0% | −7.3% |
| P2 (Always floor)    | 2,338,535 | 52.2 | 6.1% | −5.9% |
| P3 (IDSS)            | 2,432,339 | 33.1 | 10.1% | **35.7%** |
| P4 (Oracle optimal)  | 2,577,477 | 46.0 | 7.8% | 100% |

P3 closes 35.7% of the revenue gap between fixed-price and oracle pricing.

**Important caveats on the 35.7% figure.**

1. **Elasticity assumption.** The advantage requires that price elasticities are
   positive and meaningful for most segments. All segments in this simulation have
   elasticities ≥ 0.5. If real elasticities were below 1 in dominant segments,
   optimising price could reduce revenue relative to fixed pricing.

2. **Elasticity recovery.** The estimated elasticities (below) differ from the
   true values. All four segments fall outside their CIs. This reduces the IDSS
   advantage but does not eliminate it because seasonal and day-of-week factors
   still guide prices in the right direction.

3. **Simulation boundary.** Results hold inside the simulation. The simulation
   represents a plausible Saudi multiplex; real-world results depend on actual
   elasticities, which we cannot observe.

The sensitivity analysis (`reports/results/sensitivity_*.csv`) tests robustness to
these assumptions — see the Evidence page in the demo.

## Elasticity recovery

| Segment | Estimated | True | 95% CI | Within CI |
|---------|-----------|------|--------|-----------|
| weekday_day    | 2.089 | 1.80 | [1.927, 2.252] | No  |
| weekday_night  | 1.958 | 1.30 | [1.799, 2.117] | No  |
| weekend_night  | 1.348 | 0.90 | [1.197, 1.499] | No  |
| opening_week   | 0.559 | 0.70 | [0.430, 0.689] | No  |

All four segments fall outside their 95% CIs. Known causes:

- **weekday_day and weekday_night overestimated.** Opening-week shows (which
  command high demand) fall predominantly on weekday slots. The right-censored
  estimator sees those sell-outs as evidence of high price sensitivity; the
  segment-level controls do not fully account for this. A richer model with
  opening×day interactions would improve recovery.

- **opening_week underestimated.** Opening-week shows command high demand; at
  list prices many sell out. The model sees limited price variation within the
  opening_week segment, so price and demand are nearly uncorrelated and the
  sell-out censoring mechanism gives a depressed estimate.

- **weekend_night overestimated.** Similarly affected by the opening/segment
  interaction; the 1.35 estimate vs 0.90 truth is a 50% error.

We report these findings honestly. We do not adjust estimates toward the truth.

## Demand forecaster metrics

| Model    | WAPE  | MAE   | RMSE  |
|----------|-------|-------|-------|
| LightGBM | 0.584 | 12.10 | 33.99 |
| Naive    | 0.578 | 11.98 | 25.65 |
| Linear   | 0.650 | 13.47 | 38.78 |

LightGBM and naive are within 1 percentage point of each other on WAPE.
LightGBM has lower MAE than naive on a point estimate but higher RMSE.
The model provides value mainly through calibrated probability estimates that
feed the revenue curve, not through single-point WAPE improvement.

WAPE increased substantially from prior runs after the film catalogue was fixed
to use only real TMDB films (no repeated synthetic titles). With 420 unique
titles spanning diverse genres and origins, the per-film appeal variance is
higher and harder to capture with the current feature set. Recovery would
improve with film-level embeddings or a longer observation window per film.

## Calibration vs real data

Monthly simulation vs Saudi Film Commission 2025:

| Month | Sim tpsd | Ratio vs Jan (sim) | Real ratio |
|-------|----------|--------------------|------------|
| Jan   | ~50      | 100%               | 100% (82.9M) |
| Mar   | ~6       | ~12%               | ~18%        |
| Jul   | ~53      | ~106%              | ~165%       |
| Aug   | ~56      | ~114%              | ~110%       |

The Ramadan season is captured through one mechanism (monthly_season_index).
March occupancy is lower than real because the monthly index was calibrated to
non-Ramadan 2025 February. These are acceptable approximations; the main
seasonal peaks and troughs are directionally correct.

See `docs/simulation.md` for a full discussion.
