# Models

How the IDSS turns data into a price, component by component. Numbers come from
`reports/results/` and are reproduced by `make train evaluate`.

## 1. Demand forecaster (`src/cinema_idss/models/forecasting.py`)

**Question it answers:** how many tickets will this showtime sell at the reference price?

| Aspect | Choice | Why |
|---|---|---|
| Algorithm | LightGBM, Poisson objective | Ticket counts are non-negative counts; a log link matches the multiplicative way day, slot, season and film combine. |
| Features | hall type and capacity, weekday, slot, month, weekend, Ramadan, Eid al-Fitr, Eid al-Adha, school holiday, week of run, days since release, film origin, genre, runtime, TMDB rating, "rating reliable" (vote count of 100 or more), last week's tickets per show, price relative to the reference price, promo week | Everything a manager knows before the show. |
| Forbidden inputs | `tmdb_popularity`, `film_appeal`, `lambda_at_ref_price`, `true_elasticity`, raw `vote_count` | Popularity proxies the simulator's hidden film appeal; the others are the hidden truth. `tests/test_no_leakage.py` enforces the list. |
| Turnout offset | `log(last week's tickets per show + 1)` enters as a fixed offset, not as a tree feature | Trees cannot extrapolate. Films in late 2026 draw 20-33 tickets per show against at most ~12 in the 2025 training year; as a tree feature, turnout was capped and the forecast reached only 44-54% of actual sales. With the offset the trees learn how a showtime differs from its film's recent turnout, which scales. |
| Uncertainty band | P10-P90 of a negative binomial around the mean, dispersion fitted on held-out weeks | Quantile trees had the same extrapolation ceiling. The band is conservative: it covers about 95% of shows rather than 80%. |
| Price at forecast time | Pinned to the reference price | The optimizer applies the price response itself (section 3). |

**Fine-tuning (proposal Frame 04, `models/tuning.py`).** Optuna (TPE sampler,
seed 42, 40 trials) searches learning rate, leaves, minimum child samples,
subsampling and L2 strength. Each trial is scored with expanding-window
time-series cross-validation over 2025: fit on months before m-1, early-stop on
month m-1, score month m, for m = July to December. A shuffled K-fold split
would let the model see later weeks of the same film and flatter the error.
Cross-validated Poisson deviance fell from **3.43** (hand-set defaults) to
**2.42** (30% lower). Best setting: learning rate 0.074, 8 leaves, 27 minimum
child samples, subsample 0.81, column sample 0.98, L2 0.19.

**Accuracy on the held-out test period (Apr-Jun 2026, 4,550 showtimes):**

| Model | MAE | RMSE | WAPE | MAPE (shows with 10+ tickets) | Bias |
|---|---|---|---|---|---|
| LightGBM, tuned | **4.15** | **10.00** | **37.1%** | **29.7%** | **-8.3%** |
| Poisson GLM baseline | 5.25 | 12.45 | 47.1% | 38.9% | -33.3% |
| Hall/day/slot average | 7.23 | 14.48 | 64.7% | 57.4% | -40.9% |

**Known limitation.** Opening weeks of new films are under-forecast: before a
film opens there is no turnout history, and the one public signal of a big
opener, TMDB popularity, is forbidden because it leaks the hidden appeal. In the
live demo, booking pace partly fills this gap.

## 2. Price-elasticity estimator (`src/cinema_idss/models/elasticity.py`)

**Question it answers:** by how much does demand fall when the price rises, per segment?

One regression on every completed show before the test period:

    log E[tickets] = controls - elasticity_segment x (price / reference price - 1)

- **Segments:** weekday daytime, weekday night, weekend night (Friday, Saturday
  and Thursday from 19:00), opening week (a film's first week).
- **Controls:** film fixed effects (absorb film appeal and rating), hall type,
  weekday-by-slot cells, calendar events, month, week of run.
- **Identification:** inside each control cell, prices vary only through bank-card
  promotions (5-40% of a show's tickets at half price) and chain-wide promo
  weeks. That variation is unrelated to demand, so the slope is causal.
- **Censoring:** a sold-out show only says demand >= capacity. It enters the
  likelihood as P(Y >= capacity) instead of being dropped; dropping it would be
  selection on the outcome, because discounted shows sell out more often.
- **No prior.** Estimates are not pulled towards any value. Confidence intervals
  use the robust (sandwich) covariance because demand is overdispersed.

**Recovery of the simulator's hidden values (evaluation only):**

| Segment | Estimate | 95% CI | Hidden value | Inside CI |
|---|---|---|---|---|
| Weekday daytime | 1.91 | 1.75 - 2.07 | 1.80 | yes |
| Weekday night | 1.28 | 1.12 - 1.44 | 1.30 | yes |
| Weekend night | 0.92 | 0.78 - 1.07 | 0.90 | yes |
| Opening week | 0.67 | 0.53 - 0.81 | 0.70 | yes |

The hidden values are read only by `evaluation/elasticity_recovery.py`, after
the estimates are fixed.

## 3. Price optimizer (`src/cinema_idss/optimization/optimizer.py`)

For each showtime the optimizer evaluates every whole-riyal price between the
hall's floor and cap, passes each through the knowledge-base rules, and keeps the
price with the highest expected revenue:

    expected tickets(p) = E[min(Poisson(lambda x exp(-e (p/ref - 1))), seats left)]

computed exactly from the Poisson distribution. With a fixed cost per show, the
profit-maximising price equals the revenue-maximising price (proposal slide 11).

Because demand is exponential in price, revenue peaks at p = ref / e when seats
are not the constraint: elastic weekday matinees get a discount, inelastic
weekend nights and opening weeks a premium. The demand forecast moves the price
when seats run short, for example a 40-seat VIP show expecting 200 people.

**Knowledge base** (`config/business_rules.yaml`, validated with Pydantic):
hall floor and cap, at most 40% below and 25% above the list price, an
opening-night cap, at most SAR 10 change from the same hall and slot the day
before, and whole-riyal prices. Every recommendation carries a rule trace.

## 4. Explanation (`src/cinema_idss/explain/`)

- **SHAP drivers:** TreeExplainer on the forecaster. Because of the log link, a
  SHAP value s means demand x exp(s), shown as a percentage ("8th week of run
  -38%"). Turnout, being an offset, is reported with its exact contribution.
- **How the price was set** (`explain/price_story.py`): the optimizer's answer
  rebuilt in steps that add up exactly. Base price -> day / time (the audience
  segment's price sensitivity: revenue peaks at reference price / elasticity when
  seats are plentiful; "Opening week" for opening-week shows) -> demand / capacity
  (the price rises only if busy showings could sell out) -> business rules (the
  rules that move the price are flagged as binding). The customer's seat
  breakdown shows the same steps, then any manager decision and the seat zone.
- **Revenue curve:** expected revenue at every price in the hall's range, with
  the band the rules allow today shaded, so a binding cap is visible.
- **Narrative:** template sentences filled from the same steps, e.g. "Opening-week
  audiences barely react to price (elasticity 0.70) ... the opening-week cap holds
  it at SAR 37." No LLM; the text can only say what the models and rules did.

## 5. Feedback loop (proposal objective 06, `src/cinema_idss/models/feedback.py`)

Models exist in two stages. The **evaluation** stage is frozen on data before the
test period, so the evidence stays out-of-sample. The **live** stage serves the
console. The first live models know sales before 1 October 2026. "Retrain with
new bookings" on the Evidence page adds every show completed since then, with the
price actually charged and the tickets actually sold:

1. Score the current live model on the last two weeks before today.
2. Fit a candidate on data before those two weeks and score it on the same weeks.
3. Deploy a refit on everything up to today; re-estimate elasticities.
4. Log the comparison to `reports/results/feedback_log.csv` and the decision log.

Demo run (6 Dec 2026): +3,300 shows; holdout WAPE 34.7% -> 31.3%, MAE 9.90 ->
8.91 tickets, bias -22.3% -> -16.9%; elasticity CIs narrow from 0.247 to 0.222
on average. A retrain with no new shows is refused, so the comparison is never
made on data the old model has already seen. `make reset` restores the first
live models so the loop can be shown again.
