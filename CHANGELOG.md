# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Fixed
- XM stopped returning `PorcApor` and `AporEnerMediHist` (2027-01-01, for the days from 2026-11-01), which made the whole daily batch fail and froze demand and reservoirs. Both are no longer required; the run shows a warning when they are missing, and the model computes the missing inflows percentage from the inflows and the monthly historical mean (of the same calendar month, from the latest year that has it). Holes in these series do not reject the batch. Nothing estimated is stored.

### Added
- The chart of the error by days ahead on the Models page draws "repeat the last price" too (price only), as a dash-dot line with its legend entry.
- Three more price and demand experiments, all negative and recorded in `docs/model-experiments.md` (production is unchanged): a fixed-weight blend of the model, ETS and the last price (whole-horizon MASE +0.004 and -0.001 against the model, intervals that include zero), the exchange rate and Brent as features (+0.006 and +0.030 against 1.504), and adaptive conformal inference for the band (no variant improves the weak windows). XM has no maintenance or forecast metrics and wholesale gas has no daily machine-readable source.
- A live-record alert: `/api/v1/health` reports `liveRecord` (a `verdict` and the share of forecasts inside P10 to P90 over the 28 days ending on the last settled day, per target; it does not change `status`) and the `Watchdog` workflow opens an issue when it stays under 0.55 (`docs/runbook.md`, "The live record is off target").
- The reference "repeat the last price" in the production backtest of the price (error figures and a paired comparison with its interval, no band) and on the Models and For business pages. The verdicts now say "no se distingue" / "no clear difference" when the interval of the paired MASE difference includes zero, instead of "beats". The publication gate is unchanged.
- A Model Confidence Set over the methods of the dense price backtest (`pipeline/research/mcs.py`): the model is the only method in the set at 1 to 3 days (at 4 to 7 days only at the 10 % level); over the whole horizon and at 8 to 14 days it cannot be told apart from ETS or from repeating the last price. A test of a correlation between days that fades with distance for the cost calculator did not beat the current 0.7, so the calculator is unchanged. The reservoir water balance solved as a differential equation was tested as a price feature and did not pass its rule (MASE -0.040, interval [-0.112, +0.022]); production is unchanged (`docs/model-experiments.md`).
- A publication gate: a forecast that is not finite or ordered, is far from the recent price, is worse than the naive, has a miscalibrated range or starts from stale data is refused and nothing is stored (ADR 0014).
- Step guards on the price, market, contract and generation series, compared with the last stored value; required series per batch; rows after the requested range are rejected; partial generation-mix days are dropped.
- `/api/v1/health` reports `ok`, `stale` or `degraded` with reasons and ages; the forecast pages show when the forecast was issued; the `Watchdog` workflow opens an issue when the status is not `ok` or the pipeline fails.
- "Data unavailable" error screens, an `X-Data-Source` header on every API response and a gitleaks scan of the whole history in CI.
- Hydrology days that XM publishes half finished (a reservoir level of 7.6 % after 79 %) are held back at ingest instead of stored (ADR 0013).
- Results page "Volt-AI in El Niño" (ES/EN): headline figures, error by period, El Niño then and now and four forecasts drawn against what happened, with the regenerating scripts in `pipeline/research/`.
- Repository scaffolding, requirements, architecture and decision records.
- Data layer: SQL migrations, XM / Open-Meteo / NOAA clients with retries, pandera validation, idempotent loading and the `voltia` CLI (`migrate`, `backfill`, `update`, `status`).
- Handling of unsettled newest days reported by XM (ADR 0009).
- Models: LightGBM quantile forecasters with conformal calibration, seasonal-naive and ETS baselines, rolling-origin backtest, SHAP drivers, anomaly detection and the model card.
- Web: bilingual (ES/EN) Next.js app, ECharts dashboards, public REST API v1, security headers, Playwright and axe tests.
- AI analyst: streaming chat with typed tools, rate limits, Gemini Flash with Flash-Lite fallback and an offline mode.
- `voltia brief`: daily ES/EN briefing built from a template and optionally polished by Gemini; the rewrite is discarded if it adds a number that is not in the facts.
- GitHub Actions: CI for both sides and the daily pipeline workflow.

### Changed
- The P90 of a forecast stays at least a quarter of the lower half-width above the P50, so the upper side of the band no longer collapses onto the median at 1 to 2 days (`docs/model-experiments.md`; accuracy and coverage barely change).
- An XM dataset has a time budget of 300 seconds per 31-day window of a normal update, retries included, so one hanging source fails early instead of using up the 45 minutes of the run (a backfill and the first load of a dataset have no limit). The `Watchdog` also reports a daily run that reached that limit, which GitHub calls `cancelled`.
- The API cache is five minutes instead of an hour. Series requests are normalised (sorted, clamped to the history), limited to 8 series and refuse unknown parameters; `health`, `model`, `forecasts` and `openapi` have a per-client limit.
- The chat counts an IPv6 client by its /64, has an hourly cap and answers from fixed summaries when its limiter is down; the request body is read with a byte cap.
- Weather and the ONI no longer stop the pipeline when their source is down; the gate stops forecasts only when their stored data is too old. The anomaly step, the briefing and the site refresh still run when the gate refuses a forecast.
- `/api/v1/health` no longer publishes the text of pipeline errors, only a reason code.
- A hydrology or price level that really changed is held back for 3 days and then accepted (it used to wait about a week).

### Fixed
- `/api/v1/health` answers `degraded` with `database_unreachable` when the database does not answer, instead of HTTP 500. It is also cached for 30 minutes and no longer writes a rate-limit row on each request, so an uptime monitor does not keep the database awake. On 2026-12-19 the database refused connections for exceeding its quota.
- A run no longer waits for every XM dataset when XM hangs: after two XM datasets in a row run out of time the rest of XM is skipped (the required ones are read first) and the datasets that do not use XM still run (the run is still reported as failed). On 2026-12-15 five datasets waited their whole budget and the run was cancelled at 45 minutes.
- The weather forecast of the first hours of a Bogotá day, which Open-Meteo has not finished (only the last day is empty), is no longer reported as a failed dataset (an optional-dataset warning on the site and in the run): the run waits and a later run of the same date archives the complete forecast. From 07:00 Bogotá the same gap is an error. The archive keeps its rule of one complete forecast per date.
- When the weather forecast is refused for missing values, the error now says how many location-days, which lead days and which locations. It failed in the first runs of the Bogota day on 2026-11-23 and 24 (09:04 and 06:14 UTC) and was complete in the later ones; no day was lost, because the first complete run of each day stores it.
- Open-Meteo answering 503 or 429 for a minute no longer loses the day's weather: the client waits 2, 4, 8, 16 and 32 seconds over six attempts (it gave up after 15 seconds; on 2026-11-20 that left the weather of the day unloaded until the next run).
- Pooled database connections are pinged and recycled, so Neon closing idle connections no longer breaks long backfills.
- Timestamps are read as UTC, so the web no longer shows them shifted by five hours.
- The chat no longer receives an already-aborted request signal on Vercel, and an empty model stream is reported instead of shown as a blank answer.
