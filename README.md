# Tasirin Weather AI

A local, specialized AI that only does one thing: watch the weather.

No coding, no general chat — just weather monitoring and rain forecasting
for any location, learned from local observations.

## Idea
- Pull forecasts from many sources (Open-Meteo, ECMWF IFS/AIFS, BMKG, Yr.no, radar, satellite)
- A small local model learns which sources are accurate at *your* location
- Physics simulation (CAPE, humidity layers, pressure trend) corrects raw probabilities
- Your own observations (rain / cloudy / clear) train the model over time
- Output: corrected hourly rain probability, lightning risk, feels-like heat

## Status
Dataset v1 + model v1 done (2026-12-11). Android app v1 (minSdk 29): Open-Meteo hourly forecast, bundled experimental model-v1 shown beside raw probability (labelled experimental, not a verdict), hourly rain chart, 7-day calendar, local observations + CSV export, stale (>2h) label BASI.

## Honest rules
- Stale data (>2h) is labelled stale, never presented as fresh
- Local observation always wins over forecast
- Probabilities always come with context

## Platform
- Android 10+ (minSdk 29)
