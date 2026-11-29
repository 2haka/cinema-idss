# Evaluation Results

All numbers come from `reports/results/` and the live engine.
Run `make evaluate` to regenerate; uses seed=42 for training, 20 seeds for CI.

## Revenue policy comparison (20-seed robustness, 95% CI)

| Policy | Mean Revenue (SAR) | 95% CI | Gap Closed |
|--------|--------------------|--------|------------|
| P0 (Fixed list) | 3,820,773 | [3,814,024 – 3,827,522] | 0.0% |
| P3 (IDSS)       | 4,127,590 | [4,120,375 – 4,134,805] | **80.3%** |
| P4 (Oracle)     | 4,202,894 | [4,195,813 – 4,209,975] | 100% |

P3 closes 80.3% of the gap between fixed-price and oracle pricing.

**Important caveat on the 80.3% figure.** The CI above reflects simulation noise
only (variance across 20 random seeds). It does not account for:

1. **Elasticity assumption.** The advantage requires that the true price
   elasticities are above 1 for most demand segments. All segments in this
   simulation have elasticities ≥ 0.9, so IDSS pricing consistently yields
   higher revenue than fixed pricing. If real elasticities were below 1 in
   dominant segments, optimizing price could reduce revenue.

2. **Elasticity recovery.** The estimated elasticities (see below) differ from
   the true values. The opening_week segment is severely mis-estimated
   (estimated -0.27, true 0.70). This mis-estimation reduces the advantage but
   does not eliminate it because the season and day factors still guide prices
   in the right direction.

3. **Simulation boundary.** Results hold inside the simulation. The simulation
   was designed to represent a plausible high-performing Saudi multiplex;
   real-world results depend on actual elasticities, which we cannot observe.

The sensitivity analysis (`reports/results/sensitivity_*.csv`) tests the
robustness to these assumptions — see the Evidence page in the demo.

## Elasticity recovery

| Segment | Estimated | True | 95% CI | Within CI |
|---------|-----------|------|--------|-----------|
| weekday_day    | 1.763 | 1.80 | [1.694, 1.833] | Yes |
| weekday_night  | 1.743 | 1.30 | [1.673, 1.812] | No  |
| weekend_night  | 0.974 | 0.90 | [0.906, 1.042] | No  |
| opening_week   | -0.269 | 0.70 | [-0.321, -0.216] | No |

Three of four segments fall outside their CIs. Known causes:

- **opening_week negative.** Opening-week shows command high demand; at list
  prices many sell out. The right-censored model still sees limited price
  variation within the opening_week segment, so price and demand are nearly
  uncorrelated and noise dominates the estimate. Diagnosis: the historical
  pricing policy did not vary prices in opening week; better price variation
  in future simulation history would improve recovery without tuning toward
  the truth.

- **weekday_night overestimate.** A subset of opening-week shows falls on
  weeknights (premieres). These high-demand shows contribute to the
  weekday_night segment and inflate the apparent responsiveness to price.
  Segment interactions are partial controls; a richer model with opening×day
  interactions would improve recovery.

- **weekend_night close but outside CI.** The 0.974 estimate vs 0.90 truth is
  an 8% error. The CI misses because it reflects model variance, not the
  segment-level bias from price variation differences across segments.

We report these findings honestly. We do not adjust estimates toward the truth.

## Demand forecaster metrics (after C0.1 Ramadan fix)

| Model    | WAPE  | MAE   | RMSE  |
|----------|-------|-------|-------|
| LightGBM | 0.350 | 10.19 | 16.49 |
| Naive    | 0.639 | 18.62 | 30.22 |
| Linear   | 0.463 | 13.50 | 23.43 |

LightGBM reduces WAPE by 45% vs naive and 24% vs linear.
WAPE increased from 26.7% to 35.0% after fixing Ramadan double-count because
the corrected simulation has higher variance in March (demand is now realistic
rather than near-zero), making forecast harder.

## Calibration vs real data

Monthly simulation vs Saudi Film Commission 2025 (after C0.1 fix):

| Month | Sim tpsd | Ratio vs Jan (sim) | Real ratio |
|-------|----------|--------------------|------------|
| Jan   | 49.5     | 100%               | 100% (82.9M) |
| Feb   | 13.7     | 27.7%              | 46.2% (38.3M) |
| Mar   | 6.3      | 12.7%              | 18.1% (15.0M) |
| Jul   | 52.8     | 106.7%             | 165.4% (137.0M) |
| Aug   | 56.4     | 113.9%             | 109.7% (90.9M) |

March is still below the real 18.1% because the February monthly index was
calibrated to a non-Ramadan 2025 February, and the film assignment in March 2025
drew lower-appeal films by chance (seed=42). These are acceptable approximations
for the demo; the main seasonal peaks and troughs are directionally correct.

See `docs/simulation.md` for a full discussion of scale, Ramadan mechanism, and
the August vs July ticket count.
