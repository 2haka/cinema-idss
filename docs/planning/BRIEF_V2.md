# BRIEF V2: THE PRODUCT IS A CINEMA BOOKING WEBSITE, PRICED BY OUR IDSS

Read this together with docs/planning/BRIEF.md. Where they disagree, THIS FILE WINS.
- docs/planning/BRIEF.md sections 3-8, 10, 11, 13 (engine, rules, explainability, evaluation,
  code quality) and the TMDB addendum (section 14) still apply.
- docs/planning/BRIEF.md section 9 (web application) is REPLACED by this file. The existing
  web/ pages were built as a manager-only dashboard. That is not the product.
  Reuse components and the FastAPI app where they help, but rebuild the UI as
  described below.
- Deadline: live demo Sunday 6 December 2026. Feature freeze Friday 4 December
  at night. Saturday is rehearsal and bug fixes only.

======================================================================
1. WHAT WE ARE BUILDING
======================================================================
A prototype booking website for a FICTIONAL Saudi cinema chain. A visitor can
do what they do on a real cinema app: browse real films, pick a date and a
showtime, pick seats on a seat map, see the view from each seat in 3D, and
check out. The difference is that every ticket price is produced by our IDSS
and the page explains it.

There is no login. The landing screen offers two demo entries:
- "Continue as Customer": the booking website.
- "Continue as Manager": the revenue manager's console that explains and
  controls the prices. A role switcher stays in the header at all times.

Everything the system "sells" is simulated. It is a prototype of the idea.
Films, posters, synopses and cast come from TMDB. Bookings, occupancy, demand
and elasticities are simulated.

Rules for the product:
- Original brand. Pick a fictional chain name and logo. Do not use real chain
  names, logos or colours. Copy UX patterns of good cinema apps, not any
  company's identity.
- A visible "Prototype: prices and bookings are simulated" ribbon, plus the
  TMDB attribution in the footer.
- The checkout collects NO payment details. No card fields, no bank fields.
  It shows a "Demo payment: nothing is charged" step with one Confirm button.
- Customer API endpoints must never expose hidden demand, ground-truth
  elasticities, or anything from data/generated/ground_truth/. Add a test.

======================================================================
2. PHASE A: FIX THE ENGINE FIRST (Monday 30 Nov, time-boxed to one day)
======================================================================
The manager console will present analytics as evidence, so the engine must be
honest. A review of the current outputs found these problems. Fix them in this
order and print the key numbers after each.

A1. Elasticity estimator (src/cinema_idss/models/elasticity.py).
    - Delete _LITERATURE_PRIORS and the 60/40 blend. The prior values (1.5,
      1.1, 0.85, 0.65) sit next to the hidden elasticities (1.8, 1.3, 0.9,
      0.7) and the cited sources cannot be verified. That is ground-truth
      leakage. Never cite a source we have not read.
    - The raw GLM currently fails: weekday_day 0.85, weekday_night 0.35,
      weekend_night -0.83, opening_week -2.17, none inside its CI. Likely
      cause: sold-out shows are excluded, but discounted shows are the most
      likely to sell out, so the exclusion is selection on the outcome. Fit a
      right-censored Poisson model instead (a sold-out show means demand >=
      capacity), one model with segment interactions plus hall and slot
      controls.
    - Report recovery honestly in elasticity_recovery.csv. Do not tune toward
      the truth. If a regularising prior is unavoidable, make it weak,
      identical for all segments, centred on 1.0, and document it as an
      assumption.
A2. Re-run train and evaluate. Report honestly what P3 achieves, including
    whether it raises or lowers average price and occupancy versus P0. At the
    moment P3 raises price (55.2 vs 44.9) and lowers occupancy (25.6% vs
    27.9%) while the Oracle does the opposite. Do not paper over it.
A3. Calibration. The tpsd column is tickets per SHOW, not per screen per day.
    Rename it and add tickets per screen per day (national target 85; the
    simulation currently gives about 170-180). Fix the monthly season index so
    the simulated monthly shape follows the real 2025 monthly revenue (July
    peak, March trough, Q4 as an even split), and explain or remove the May
    2026 spike.
A4. Evaluation completeness: sensitivity (elasticity multipliers,
    misspecified elasticity, demand scale, tight/base/loose rules), 20 seeds
    with 95% CI, forecast metrics (MAE, RMSE, WAPE, MAPE) for the forecaster
    and both baselines, breakdowns by segment and hall type.
Checkpoint: stop and report the numbers before starting Phase B.

======================================================================
3. THE DEMO WORLD
======================================================================
3.1 Clock. config: DEMO_TODAY (default 2026-12-06). The site always behaves as
    if today is DEMO_TODAY. The booking window is DEMO_TODAY to +13 days.
3.2 Extend the simulator calendar to 2026-12-31 so the window has season,
    day-of-week and event features. Retraining on data up to June 2026 is fine.
3.3 Films. Extend scripts/fetch_films.py to also fetch films released
    2026-09-01 to 2026-12-31 (TMDB region SA). For films in the demo window
    also cache: backdrop (w1280), poster (w500), top 5 cast names, genres,
    runtime, overview, original language, certification if available. Commit
    the cache. The site shows 10-14 "Now showing" films and a "Coming soon"
    row. Include Arabic, Saudi, Indian and Hollywood titles. Where TMDB lacks a
    Saudi or Arab title, add a clearly fictional film with a generated
    typographic poster, and flag it in the data.
3.3a Customer-facing pages may show TMDB rating and genre. The leakage rule
    only protects the forecaster and optimizer features. Keep it.
3.4 Halls and seats. Reuse the 10 halls from docs/planning/BRIEF.md (6 Standard x 150, 2
    Premium x 120, 1 IMAX x 250, 1 VIP x 40). Every hall gets a real seat
    layout in config/halls.yaml: rows, seats per row, aisle gaps, row pitch,
    seat width, rake (height gained per row), screen width, height and
    distance. Capacities must still match. Suggested: Standard 10x15, Premium
    8x15, IMAX 10x25, VIP 5x8. Row letters A..J from the front.
3.5 Showtimes. 5 per hall per day, as before. Films are assigned to halls by
    expected popularity.
3.6 Seeded bookings. Every showtime in the window starts with booked seats
    consistent with the simulated occupancy at DEMO_TODAY (later days are
    emptier, tonight is fuller). Seats cluster realistically: groups of 2-4
    adjacent seats, centre seats first. Store in SQLite, so bookings made on
    the site are persistent and "Reset demo" restores the seed.
3.7 History for analytics. The manager console needs evidence. Use the
    simulated 2025-2026 history from the engine, filtered by film, segment and
    hall type, to show "past showtimes like this one".

======================================================================
4. SEAT-LEVEL PRICING
======================================================================
Final seat price = showtime price from the IDSS, then a small seat-zone
adjustment from the knowledge base, whole riyals, inside the rules.

4.1 Showtime price. The existing optimizer, with one change: expected tickets =
    E[min(Poisson(lambda(p)), remaining_seats)], where remaining_seats =
    capacity minus seats already booked. So filling halls raise the price
    through remaining capacity, not through a hand-written surge rule.
    Recompute after every booking, but limit the change to the knowledge-base
    "max price change per update" (default +/- SAR 3 or 8%, whichever is
    smaller) and never above the cap.
4.2 Seat zones from geometry, not opinion. For each seat compute distance to
    the screen, horizontal off-axis angle and vertical viewing angle. Classify:
      Prime (central, mid-to-rear third), Standard, Side (strong off-axis
      angle), Front (steep vertical angle, neck strain).
    Multipliers live in config/business_rules.yaml (assumptions): Prime +10%,
    Standard 0%, Side -5%, Front -15%. VIP and IMAX use their own tables.
    Accessible seats are always priced at Standard.
4.3 Fairness rules (extend business_rules.yaml): price floor and cap per hall
    type, max deviation from list price, max spread between zones inside one
    showtime (25% of the showtime price), one price for every customer (no
    personalisation, nothing tied to payment cards), price locked for 10
    minutes once a customer starts checkout.
4.4 Price breakdown (the "details box" under the seat price). Every seat quote
    returns an ordered list of lines whose SAR amounts SUM EXACTLY to the final
    price. Use sequential counterfactual attribution:
      1. Base list price for this hall type and time of day.
      2. Day of week.
      3. Time slot.
      4. Film: week of run and popularity tier.
      5. Season or event (Eid, Ramadan, school holiday).
      6. Seats already booked (remaining capacity).
      7. Fairness rules (floor, cap, max change), shown only when they bind.
      8. Seat zone (Prime / Standard / Side / Front, with angle and distance).
      9. Rounding to a whole riyal.
    Lines 2-6 are computed by re-running the optimizer with that factor moved
    from neutral to its actual value, in that order, and taking the change in
    price. Any residual goes into a "Model baseline" line so the sum is exact.
    Each line carries a plain-language reason ("Thursday night: higher demand",
    "4th week of run: fewer viewers"). Add tests: the lines sum to the price,
    the price respects every rule, the customer endpoint leaks nothing hidden.

======================================================================
5. CUSTOMER WEBSITE
======================================================================
Design bar: it must look like a real, professional product, not a class
project. Smooth transitions, skeleton loaders, careful spacing, real
photography from TMDB backdrops, consistent iconography, empty and error
states. Use the frontend-design skill. Make a distinct visual identity (not
the red-and-gold slide theme, not a generic dark template). Bundle fonts
locally (no runtime CDN), so it runs offline.

Pages and behaviour:
1. Home. Full-width hero carousel from backdrops with title, genres, "Book
   now". Now Showing grid with filters (date, genre, language, hall format)
   and search. Coming Soon row. Each poster card shows a "from SAR X" price
   for the selected date.
2. Film page. Backdrop, poster, synopsis, runtime, genres, language, rating,
   cast. A 14-day date strip. Showtimes grouped by hall format (Standard,
   Premium, IMAX, VIP) with the price from each time, and a demand tag on each
   time: "Quiet: lowest price", "Popular", "Filling fast", "Last seats",
   "Sold out". Times in the past are disabled.
3. Seat selection. Curved screen on top, rows A..J, aisles, legend. Seats show
   available / booked / selected, tinted by zone. Hover shows the seat price.
   Select up to 8 seats. Clicking a seat opens the 3D view (section 6). The
   panel under the map shows, for the focused seat, the seat price in large
   type and directly under it the price breakdown box from 4.4. The side
   summary lists selected seats and the total. "Best available" button picks
   the best-value seats for N people.
4. Checkout. Summary, price-lock countdown, the demo payment step (no payment
   fields), Confirm.
5. Ticket. Booking reference, film, hall, time, seats, offline-generated QR
   code, total, and "Add to My bookings".
6. My bookings (kept in the browser and the database).
7. Arabic and English with full RTL support (stretch goal; do it last).
Responsive: designed for 1920x1080 and a laptop at 1440x900; usable at phone
width.

======================================================================
6. THE 3D VIEW FROM THE SEAT
======================================================================
Use three.js through @react-three/fiber and @react-three/drei, procedural
geometry only, offline, 60 fps on a MacBook Air (instanced meshes for seats).
- A hall model built from config/halls.yaml: stepped floor, rows of seats,
  aisles, side walls, ceiling, dim lighting, an exit sign, a screen.
- The screen shows the film's backdrop as a texture, with a soft glow. IMAX
  has a bigger, taller screen.
- Camera: placed at the clicked seat, eye height 1.1 m above that seat's
  floor, looking at the screen centre, FOV 55. Smooth animated transition when
  the user picks another seat. Dragging lets the user look around within
  +/-35 deg horizontally and +/-15 deg vertically.
- A toggle for "Hall overview": an orbit camera showing the whole hall with the
  chosen seat highlighted.
- Next to the view, show computed facts: distance to the screen (m),
  horizontal angle, vertical angle, how much of the field of view the screen
  fills (%), and the seat zone. These are the same numbers the seat-zone rule
  uses, so the 3D view and the price agree.
- The Instagram reel the team liked as an example could not be read. If
  screenshots exist in docs/reference/seat_view/, read them and match that
  presentation style (layout of the seat panel and the POV view). Otherwise
  follow this spec.

======================================================================
7. MANAGER CONSOLE
======================================================================
Sidebar navigation. Same visual identity as the customer site but denser and
data-led. Pages:
1. Overview: for the next 7 days, expected revenue under IDSS pricing versus
   fixed list prices, occupancy, average price, shows likely to sell out or run
   empty, and alerts.
2. Pricing board: date selector, a grid of halls x time slots coloured by
   price index (recommended price vs list price), with film posters. A global
   switch in the header: "Pricing mode: Fixed list prices | IDSS prices". It
   changes what the customer site charges, live, which is the main demo
   moment.
3. Showtime analysis (the "why" page). For one showtime: narrative in plain
   English; the price waterfall (the same lines as the customer's breakdown);
   demand forecast with a P10-P90 band; the revenue-versus-price curve with
   list price, recommended price, floor and cap; SHAP drivers; the segment's
   elasticity with its CI; a table "Past showtimes like this" from the
   simulated history with price, occupancy and revenue; the rule trace; actions
   Approve or Override (new price and a required reason).
4. Films: per film revenue, occupancy, price index, week-of-run decay.
5. Evidence: policy comparison P0-P4 with 20-seed CIs, sensitivity, segment
   and hall breakdowns, forecast accuracy, elasticity recovery, calibration
   fit. Every number comes from reports/results/.
6. Rules (knowledge base): view and edit rules with validation. Changes are
   logged and prices recomputed. Includes the seat-zone table.
7. Decision log: every approval, override, mode switch and rule change.
8. About: problem, assumptions, data sources with links, the four-component
   architecture diagram, TMDB attribution.
Approval flow (AUGMENT): the customer site charges the last approved price.
At demo start, most showtimes are approved, a few are "Pending". The manager
can approve all, approve one, or override. An override is what customers see.

======================================================================
8. LIVE LINK BETWEEN THE TWO ROLES
======================================================================
Customer and manager share one backend and one database. These must work live:
- Book seats as a customer, then open the manager console: occupancy and the
  price for that showtime have changed.
- Override a price or switch the pricing mode in the manager console, then
  reload the customer page: the new price shows.
- "Reset demo" restores the seeded bookings, approvals and mode.

======================================================================
9. API ADDITIONS
======================================================================
Customer: GET /api/customer/films, /films/{id}, /showtimes?film_id=&date=,
/showtimes/{id}/seats (layout, booked seats, per-seat price with breakdown),
POST /api/customer/quote (seat set), POST /bookings, GET /bookings.
Manager: GET /api/manager/overview, /board?date=, /showtimes/{id}/analysis,
/films, PUT /pricing-mode, POST /showtimes/{id}/approve and /override,
POST /demo/reset.
Serve posters and backdrops from the local cache. Add a Vite proxy so the web
app calls /api (no hard-coded localhost:8000) and show a clear error state with
a Retry button instead of "Failed to fetch".

======================================================================
10. PLAN AND CHECKPOINTS
======================================================================
Mon 30 Nov   Phase A engine fixes, demo world data, API for films, showtimes,
             seats and quotes. CHECKPOINT: print Phase A numbers.
Tue 1 Dec    Customer site: home, film page, showtimes, seat map, seat prices
             and the breakdown box.
Wed 2 Dec    3D seat view, checkout, ticket, My bookings, bookings changing
             occupancy and prices.
Thu 3 Dec    Manager console, approval flow, pricing-mode switch.
Fri 4 Dec    Polish, design QA at 1920x1080, 1440x900 and phone width,
             offline check, docs (architecture, simulation, models,
             evaluation, assumptions), README, clean-clone run. Feature
             freeze at night.
Sat 5 Dec    Rehearsal, fixes only. Arabic/RTL only if everything else is done.

After each day: tests and linters pass, commit, short summary with the key
numbers and a list of anything cut or risky. If something must be cut to hold
the deadline, cut in this order: Arabic/RTL, "Films" page, "Best available".
Never cut: seat map, 3D view, breakdown box, manager "why" page, pricing-mode
switch, the honesty of the evidence page.

======================================================================
11. DONE MEANS
======================================================================
- A clean clone runs offline with the documented commands.
- Customer flow works end to end: film, date, time, seats, 3D view, price box,
  checkout, ticket.
- Manager flow works end to end: board, why page, approve/override, mode
  switch, evidence, rules, log.
- Breakdown lines sum exactly to the price (tested). Prices respect all rules
  (tested). Customer API leaks nothing hidden (tested).
- No payment fields anywhere. No real chain branding. Prototype ribbon and TMDB
  attribution visible.
- Every number in the UI and docs comes from reports/results/ or the live
  engine. Nothing invented.
- Final message lists headline results, assumptions and known limitations.

======================================================================
12. ADDENDUM: FILM RATING AND TURNOUT ARE PRICING CRITERIA
======================================================================
The price must depend on the film itself: how well it is rated and how much
audience it draws. This overrides the leakage rule in docs/planning/BRIEF.md section 14.3
and CLAUDE.md, which banned ratings from the forecaster. Replace that rule with
the one below, update tests/test_no_leakage.py to match, and update CLAUDE.md.

12.1 Turnout (learnable from history, no caveat)
- Film turnout = the film's tickets per show in the previous 7 days (already a
  forecaster feature) plus, in the live demo, the booking pace of this showtime:
  seats booked so far compared with what the model expects at this many days
  before the show.
- Show it as "Film turnout" in the breakdown (line 4) and "Booking pace" (line
  6), with plain wording: "Strong turnout: 62 tickets per show last week".

12.2 Rating (allowed, but only with an explicit, documented effect)
- The ratings come from a TMDB snapshot taken today. Using them for 2025 shows
  is lookahead, and the hidden appeal prior is already built partly from
  popularity. So do NOT let the forecaster use TMDB popularity, and do NOT let it
  use rating unless the hidden demand model contains an explicit rating effect
  it can learn:
    rating_effect = clip(1 + k * (vote_average - 6.5), 0.8, 1.25)
  with k in config as an assumption, applied as a separate factor in the hidden
  demand model. vote_count below a threshold means the rating is ignored
  (rating_effect = 1), documented as "too few votes to trust".
- The forecaster may use vote_average and a boolean "rating reliable". It must
  never use popularity or the raw hidden appeal. The leakage test enforces
  exactly that list.
- Be honest in docs/assumptions.md: the rating effect is an assumption, so any
  claim that "ratings drive demand" is a property of the simulation, not a
  finding about real cinemas.

12.3 Customer and manager views
- The customer breakdown line for the film reads like "Well rated, strong
  turnout: +SAR 4". A weakly rated film with low turnout reads "Lower demand:
  -SAR 3". Show the film's TMDB rating on the film page.
- The manager "why" page adds a small panel: rating, votes, last week's tickets
  per show, booking pace, and the film's price index against the chain average.
- Fairness: ratings and turnout move the showtime price only inside the rules in
  section 4.3. The opening-night cap still applies.
