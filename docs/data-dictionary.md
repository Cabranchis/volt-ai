# Data dictionary

All daily values live in `series_daily (series, day, value)`; hourly values in `series_hourly (series, day, hour, value)`. Dates are calendar dates in Colombia (UTC-5, no daylight saving). Plausible ranges are enforced in [`pipeline/src/voltia/schemas.py`](../pipeline/src/voltia/schemas.py).

## Daily series

| Series | Meaning | Unit | Source (metric) | Notes |
| --- | --- | --- | --- | --- |
| `demand_kwh` | National electricity demand (SIN) | kWh/day | XM `DemaSIN` | Held back until it reconciles with generation (ADR 0009) |
| `price_mean_cop_kwh` | Mean of the 24 hourly spot prices | COP/kWh | XM `PrecBolsNaci` | Simple mean, not volume weighted |
| `price_max_cop_kwh` | Highest hourly spot price of the day | COP/kWh | XM `PrecBolsNaci` | |
| `reservoir_pct` | Useful reservoir volume, system | fraction 0..1 | XM `PorcVoluUtilDiar` | |
| `reservoir_kwh` | Useful reservoir volume, system | kWh of energy | XM `VoluUtilDiarEner` | |
| `inflows_kwh` | Hydrological inflows, system | kWh/day | XM `AporEner` | |
| `inflows_pct` | Inflows relative to the historical mean | ratio (1.0 = mean) | XM `PorcApor` | Can exceed 1. Not required: when XM does not publish it, the model computes it from `inflows_kwh` and the monthly historical mean, without storing it |
| `inflows_hist_mean_kwh` | Historical mean inflows for that day | kWh/day | XM `AporEnerMediHist` | Not required: XM stopped publishing it on 2027-01-01 for the days from 2026-11-01 |
| `gen_total_kwh` | Total generation, system | kWh/day | XM `Gene` (Sistema) | Only complete 24-hour days |
| `gen_hydro_kwh` | Generation by hydro plants | kWh/day | XM `Gene` (Recurso) + `ListadoRecursos` | |
| `gen_thermal_kwh` | Generation by thermal plants | kWh/day | same | |
| `gen_solar_kwh` | Generation by solar plants | kWh/day | same | Resource types `SOLAR` and `Solar` are merged |
| `gen_wind_kwh` | Generation by wind plants | kWh/day | same | |
| `gen_cogen_kwh` | Generation by cogenerators | kWh/day | same | |
| `gen_other_kwh` | Resources missing from the current catalogue | kWh/day | same | About 1.4 % in early 2018, 0 % since 2022 (retired plants) |
| `weather_temp_c` | Mean temperature, average of Bogotá, Medellín, Cali, Barranquilla | °C | Open-Meteo | |
| `weather_precip_mm` | Precipitation, average of the same four cities | mm | Open-Meteo | |
| `oni` | Oceanic Niño Index (3-month season), stored on the first day of the central month | °C anomaly | NOAA CPC | Monthly; values above +0.5 sustained are El Niño |
| `dispatch_cost` | Marginal cost of the programmed dispatch, mean of the 24 hours | COP/kWh | XM `CostMargDesp` | Programmed the day before it applies, so it is known for days XM has not settled yet (ADR 0012) |
| `scarcity_price` | Scarcity price | COP/kWh | XM `PrecEsca` | Published about 3 days late |
| `contract_price` | Average contract price, all markets | COP/kWh | XM `PrecPromCont` | Published about 5 days late; has gaps of weeks |
| `contract_price_unreg` | Average contract price, unregulated market, mean of the 24 hours | COP/kWh | XM `PrecPromContNoRegu` | Same gaps as `contract_price` |
| `spill_kwh` | Energy spilled by the reservoirs | kWh/day | XM `VertEner` | XM lists only days with spilling; days with a turbined volume and no listing are stored as 0 |
| `turbined_m3` | Water turbined by the hydro plants | m³/day | XM `VolTurbMasa` | |
| `reservoir_capacity_kwh` | Usable reservoir capacity, system | kWh of energy | XM `CapaUtilDiarEner` | |

## Hourly series (last 90 days only)

| Series | Meaning | Unit |
| --- | --- | --- |
| `price_cop_kwh` | Hourly national spot price | COP/kWh |
| `generation_kwh` | Hourly system generation | kWh |

## Other tables

| Table | Purpose |
| --- | --- |
| `model_runs` | One row per training run: dates, backtest metrics (model and baselines), parameters |
| `forecasts` | P10/P50/P90 per target and day, with top SHAP drivers. Only the 10 most recent runs are kept |
| `entity_daily` | Per reservoir and per river: `reservoir_kwh`, `reservoir_capacity_kwh`, `inflows_kwh`, `inflows_hist_mean_kwh` (XM metrics VoluUtilDiarEner, CapaUtilDiarEner, AporEner, AporEnerMediHist), loaded by the optional dataset `xm_regional` |
| `entity_catalog` | Hydrological region of each reservoir and river (XM ListadoEmbalses and ListadoRios), replaced on every ingest |
| `weather_forecast_log` | Open-Meteo's forecast for today and the next 15 days, as issued on each day, at the four demand cities and five points near reservoirs (Guatapé, San Carlos, Chivor, Betania, Salvajina): `precip_mm`, `temp_c`, `lead_days`, plus the `model` (pinned to `gfs_seamless`, which serves all 16 days) and `fetched_at`. Loaded by the optional dataset `weather_forecast`; an incomplete forecast is refused, the first complete one of each date is kept as a unit, and rows are never pruned or revised. Runs at 03:43, 04:50 and 05:07 Bogotá (2026-12-13 to 15) found only the last day (lead 15) empty and no forecast was first stored before 06:40 Bogotá (the provider's exact hour is not known), so a run in the first hours of the day that finds only that day empty waits (the dataset stays `ok`, `waiting, not stored yet`) and a later run of the same date stores the whole unit; from `weather_forecast_ready_hour` (07:00 Bogotá) the same gap is an error. If no run stores a complete forecast after that hour, the date is missing (2026-12-01 and 2026-12-14 are). It exists to test, once a few months have accumulated, whether rain forecasts help the price model: forecasts issued in the past cannot be recovered |
| `forecast_log` | Every forecast as first issued, keyed by target, origin and day, never pruned or revised. The web scores it against the settled series on the models page |
| `anomalies` | Atypical days per target with severity, direction and method |
| `briefings` | Daily executive summary per language and its origin (`gemini` or `template`) |
| `rate_limits` | Counters for the chat endpoint |
| `ingest_log` | Last outcome per dataset (`xm_daily`, `xm_price`, `xm_market`, `xm_contracts`, `xm_regional`, `xm_generation`, `xm_mix`, `weather`, `weather_forecast`, `oni`) |
