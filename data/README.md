# Dataset v1

Built by `scripts/build_dataset.py` from free-text weather logs
(hourly multi-source log + calibration/observation log). Re-runnable and
idempotent; source paths via `--hourly` / `--calibration` or env
`WEATHER_HOURLY` / `WEATHER_CALIBRATION`.

## Files (2026-12-11 build)

| File | Rows | Range |
|---|---|---|
| `hourly-features.csv` | 766 | 2026-11-10 11:12 .. 2026-12-11 13:12 WIB |
| `observations.csv` | 157 | labels: 6 rain, 109 dry, 42 mini/unlabelled |
| `dataset-v1.csv` | 115 | observations joined to nearest previous hourly row (max 3h gap): 6 rain, 109 dry |

## Schema

`hourly-features.csv`: `timestamp`, `hour`, `stale` (1 if the log line is
marked BASI/STALE), then per source `pop_<source>` (%) and `mm_<source>` for
weather_com, bmkg, meteoblue, weather_and_climate, open_meteo, windy,
ventusky, openweather, tomorrow_io, weatherapi, yr_no, wttr, accuweather,
ecmwf_ifs, aifs; plus `sim_pct`, `sim_stale`, `vonis_pct`, `radar_echo`
(0 = radar clear, 1 = echo mentioned), `aqi`, `pm25`, `pm10`,
`pressure_hpa`, `humidity_pct`, `wind_kmh`, `gust_kmh`, `feels_c`, `uv`,
`cape`.

`observations.csv`: `obs_id`, `timestamp`, `condition`, `kind`
(utama/mini), `rain` (1/0/empty), `lightning` (1/0/empty).

`dataset-v1.csv`: all hourly feature columns plus `obs_id`,
`obs_timestamp`, `condition`, `rain`, `lightning`. This is the training
table: features at/before the observation hour -> observed label.

## Honest limitations

- Source logs are free text. Values are regex-extracted; anything not
  readable stays empty. A per-source PoP/mm is the entry for the run hour
  when an `HH:00` entry is found, otherwise the first value in that
  source's segment, which may belong to a neighbouring hour.
- Labels come only from the owner's field observations. Mini heat/wind
  surveys carry no rain label. Class balance is heavily dry
  (6 rain vs 109 dry in the joined set) — this period was mostly dry at
  the observation point; do not train a naive classifier on this alone.
- Stale rows are flagged (`stale`/`sim_stale`), not removed.
- One location's history so far; the app/model is meant to be general and
  learn per-location from each user's own observations.
- No model accuracy is claimed. This is dataset v1 only.
