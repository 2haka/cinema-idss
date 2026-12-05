# Demo run sheet (Sunday 6 December)

The deck is `CinePrice_IDSS_final_updated.pptx`: the original 18 slides with slides 12
and 13 updated to match the app. Present slides 1-11, switch to the browser at slide 12,
come back for slide 15.
Every number below was checked against the app after `make reset` on 5 December.

## 1. Fifteen minutes before

```bash
make reset     # starting models, bookings and decision log (about 10 seconds)
make demo      # API on port 8000, website on port 5173; leave this terminal open
```

Open three browser tabs at 100% zoom:

| Tab | URL |
|---|---|
| A · customer | `http://localhost:5173/customer` |
| B · manager | `http://localhost:5173/manager` |
| C · Violent Night 2 page | `http://localhost:5173/manager/showtime/2026-12-06_std6_1300` |

Check before the audience arrives: tab B's red banner shows **33 showtimes awaiting
approval**, and clicking a seat in tab A opens the 3D view (not a "graphics
acceleration" message; see section 6). If it shows fewer, someone rehearsed: run `make reset` again.

After any rehearsal, run `make reset` again. Bookings, approvals, overrides and retrains persist.

## 2. Slides 1-11 (about 7 minutes)

Do not re-present the market, the literature or the decision process: the proposal
covered them. Spend the time on what the system does.

- **Slides 4-7:** the IDSS types, the layers, the agent loop and human-in-the-loop, each shown as the component we built. On slide 6 say "the optimizer is a utility-based agent; retraining is the learning element".
- **Slide 9:** the forecast and elasticity results. Say that the "True" column is the value we set in the simulator, an assumption, so recovering it shows the method works on demand of that shape.
- **Slide 10, rules:** production rules fired in a fixed order; the hall floor and cap always win. The opening rule applies for the film's whole opening week.
- **Slide 11, CSP:** variables, domains, constraints (the day-to-day limit links neighbouring days), objective.

## 3. Live demo (about 8 minutes)

Do the steps in order. "Check" lines are what the screen must show; if it shows
something else, see section 6.

### Customer side (slide 12 is on screen)

1. **Tab A.** Scroll the film list. Say: "Films and ratings are real TMDB data; sales are simulated, as the badge says."
2. Click **Breeder**, then **Today**, then the **IMAX SAR 60** showtime (19:00).
3. On the seat map, **right-click seat E8** (row E, seat 8).
   - Check: Base price +70, Day / time −15, Demand / capacity —, Business rules +5 ("Within SAR 10 of yesterday's SAR 70"), Seat zone (Front) −7, **Total SAR 53**.
   - Say: "Every line comes from the model or a rule. Weekday-night audiences are price-sensitive, so revenue peaks at SAR 55. Prices may move only SAR 10 a day, and yesterday was SAR 70, so the price is SAR 60. Front seats are 15% cheaper."
4. Close the panel, select **two seats**, click **Confirm Booking**. Say: "No payment in the prototype."

### Manager side

5. **Tab B, Dashboard.** Point at the two alerts (**33 awaiting approval**, **28 shows forecast below 3 tickets**) and the **+5.2% vs fixed price** figure for the next 7 days.
6. **Pricing Board.** Point at the date tabs: they run to **Sat 12-19**, the same 14 days a customer can book, and each cell shows the film's poster and TMDB rating. Click **Thu 12-10**. Point at **Madden**, standard hall: **13:00 SAR 21**, **19:00 SAR 40**. Click **12-12** (Saturday): Madden SAR 41-45, Breeder IMAX up to **SAR 75**.
   - Say: "Matinee audiences react strongly to price, so they get a discount. Weekend evenings barely react, so they pay more."
7. **Tab C (Violent Night 2, today 13:00, pending).** Read the red box, then point at each card.
   - Check: the poster, TMDB rating and genres under the title; recommended **SAR 37**, list SAR 34, forecast **8 tickets**, elasticity **0.70**, "Opening-week cap: at most SAR 37" marked **BINDS**, SHAP "1st week of run ×7.9".
   - Say: "Revenue would peak at SAR 56, but the opening-week cap holds it at 37. That's the knowledge base overruling the model."
8. **Human-in-the-loop, before approval.** In tab A open Violent Night 2 → Today → Standard 13:00 and right-click **H14**.
   - Check: a **Manager decision −3** line, "On sale at the last approved price until the manager reviews SAR 37"; total SAR 34.
   - Back in tab C, click **Approve SAR 37**. Right-click H14 again: the line is gone and the total is SAR 37.
   - Say: "Nothing reaches the customer until a person approves it."
9. **Override.** Open `/manager/showtime/2026-12-06_std2_1300` (Ramayana, today 13:00).
   - Check: recommended **SAR 24**; "Within SAR 10 of yesterday's SAR 34" binds.
   - Override to **30** with the reason "School group booking expected". Open **Decision Log**: both decisions are listed with time and price.
10. **The forecast moving a price (optional, 30 seconds).** Open `/manager/showtime/2026-12-09_prm1_1300` (Hunger Games, Wednesday, premium).
    - Check: "Demand / capacity **+3**: busy shows could sell out, so the price rises".
    - Say: "This is one of only 6 shows in the demo window where the forecast changes the price. Usually price sensitivity and the rules decide."
11. **Evidence & Learning.** Show the policy table and sensitivity. Then click **Retrain with new bookings** (about 4 seconds).
    - Check: 3,300 new shows; forecast error **34.7% → 31.3%** on two weeks the old model never saw.
    - Retrain is always the **last** live step: afterwards the models differ from the seeded prices.

Return to the deck at **slide 15**.

## 4. Slides 15-18 (about 3 minutes)

- **Slide 15:** +3.7% revenue, 20 of 20 seeds (profit +9.3% at an assumed SAR 300 per screening). Say the occupancy column yourself before anyone asks: the IDSS fills more seats only on weekday matinees (4.3% → 5.4%); overall it is 6.8% vs 7.2%, because the revenue-maximising price is not the seat-filling price.
- **Slide 16, limitations, item 05 "Oracle under review":** say "the oracle is the same optimizer given the simulator's true demand; our elasticities are within 0.11 of the truth, so tying it is the expected result."
- **Slides 17-18:** coming attractions, then questions.

## 5. Questions you are likely to get

**Where do the "true" elasticities come from?** They are our assumptions, set in
`config/simulation.yaml`. The simulator uses them to generate sales; the model never sees
them. Recovering them shows the method works when demand has the assumed shape. It does
not show real Saudi audiences behave this way.

**Does the forecast actually change the price?** Rarely: in 6 of the 700 demo showtimes.
With this demand shape the best price is the reference price divided by the elasticity,
unless seats run out, and at about 11 tickets per show they almost never do. The forecast
still drives expected revenue, sell-out risk and the empty-show alerts.

**Why does slide 9 say 1.91 but the app says 1.82 for weekday daytime?** Slide 9 is
the evaluation model, trained on data to March 2026 and scored on April-June. The app runs
the live model, trained on data to 30 September 2026. Each value lies inside the other's
95% interval.

**Why can a Standard ticket cost more than a Premium one at the same time?** Each showtime
is optimised on its own, for its own film, so a popular film in a Standard hall can
cost more than a weak one in Premium (10 of 210 same-slot pairs). A tier-order rule, a
binary constraint across halls, is the next constraint we would add.

**Why is the forecast range so wide ("likely 0-214")?** One spread is fitted for all
shows, and most shows are nearly empty, so the band is wide. It is honest, not precise.

**"×21" in the SHAP drivers looks huge.** The film drew 90 tickets per show last week,
against a few for an average film. The bar is relative to an average showtime.

**Why is the IDSS below fixed prices on Friday 11 December?** The day-to-day rule limits
how fast prices can rise into the weekend: it holds 38 of that day's 50 prices below what
the model wants. That is the cost of the fairness rule.

**Why "CineStar" on the customer site?** It is our fictional cinema's booking site;
CinePrice is the decision support system behind it.

**The proposal promised occupancy gains. Where are they?** Only on weekday matinees
(4.3% → 5.4%), where audiences are price-sensitive and the IDSS discounts. On weekend
nights and opening weeks it charges more and sells slightly fewer seats, which is what
the oracle does too: the revenue-maximising price is not the seat-filling price.

**Why not log-log regression, SciPy and Streamlit as proposed?** Log-log regression
breaks when a show sells out (sales stop at capacity), so the Poisson model treats those
shows as "at least this many". With SAR 1 steps, checking every price is exact and
fast, so a numerical solver adds nothing. A customer site needed a real web app, which
Streamlit could not provide.

**Sensitivity: what if your elasticity estimates are wrong?** Revenue vs current practice
with the estimates scaled: ×0.5 −2.0%, ×0.75 +2.5%, as fitted +3.7%, ×1.25 +3.0%,
×1.5 +0.8%. Tight rules +2.6%, loose rules +4.4%. Across true audiences ×0.75 / ×1.0 /
×1.25 the IDSS earns more in every case, so maximin, maximax, the alpha-index rule,
minimax regret and the principle of insufficient reason all choose it.

**What stops a bad price?** Hall floor and cap, at most 25% above and 40% below list, an
opening-week cap, at most SAR 10 change per day, and a manager approval for every price.

**Is TMDB popularity used?** No. It stands in for the simulator's hidden film appeal, so
using it would leak the answer. A test enforces this.

## 6. If something goes wrong

| Problem | Fix |
|---|---|
| Clicking a seat shows "The 3D view needs graphics acceleration" | Chrome cannot use the GPU. Prices and the breakdown still work. To get the 3D view: Chrome Settings → System → turn on "Use graphics acceleration when available", relaunch Chrome, and check that `chrome://gpu` lists WebGL as hardware accelerated. |
| "Could not load" or a 502 error | The API stopped: press Ctrl+C, then `make demo`. |
| The banner shows fewer than 33 pending | A rehearsal approved some: `make reset`, then `make demo`. |
| A number differs from this sheet | Models were retrained: `make reset`, then `make demo`. |
| Posters are title cards | The poster images are cached only on the laptop that downloaded them (not in git). Present from that laptop; prices and explanations work either way. |
| Retrain says "no new shows" | It already ran: `make reset`. |
