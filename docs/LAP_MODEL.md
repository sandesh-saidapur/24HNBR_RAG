# Lap-time model

Generated 2026-11-26 from the official sector records. The model is a ridge regression written in numpy, and it is scored on cars it never saw in training.

## What was scored

- Racing laps scored: **5449**
- Excluded: 4102 pit or pit-box stop laps, 604 stoppages over 900 s, 2 impossible laps under 300 s
- Training cars: 126; held-out cars: 32

## Forecast accuracy on held-out cars

Each forecast uses only the car's earlier laps and the field's median for the previous lap number.

| Method | Mean absolute error (s) |
| --- | --- |
| previous lap | 17.86 |
| ridge model | 17.97 |
| average of last three laps | 20.31 |
| car's median so far | 30.45 |

The best method on this data is **previous lap**. A linear model does not beat the simple previous-lap baseline, because lap-to-lap variation is mostly traffic and driving. A forecast that does better would need non-linear models or information from the lap itself, which is not available before the lap starts.

## Anomalies

Laps more than four robust standard deviations (sigma = 15.44 s) away from the model's forecast: **120** laps. Each one is a lap that looks unusual, not a confirmed error. Car 90's laps alternate between about 560 s and 830 s, which may be a lap numbering or timing problem and is worth checking against the organiser's lap records.

| Car | Lap | Lap time (s) | Expected (s) | Difference (s) | Slowest sector | Over the car's usual sector (s) |
| --- | --- | --- | --- | --- | --- | --- |
| 90 | 83 | 856.9 | 581.6 | 275.3 | n/a | n/a |
| 90 | 84 | 557.7 | 829.1 | -271.3 | n/a | n/a |
| 90 | 41 | 574.0 | 812.5 | -238.5 | n/a | n/a |
| 90 | 9 | 554.6 | 753.2 | -198.5 | n/a | n/a |
| 90 | 8 | 772.1 | 585.4 | 186.6 | n/a | n/a |
| 667 | 7 | 767.8 | 605.2 | 162.6 | n/a | n/a |
| 90 | 40 | 830.6 | 669.7 | 160.9 | n/a | n/a |
| 50 | 32 | 763.1 | 604.6 | 158.6 | 7 | 42.3 |
| 667 | 8 | 602.4 | 754.7 | -152.3 | n/a | n/a |
| 90 | 32 | 747.3 | 598.2 | 149.1 | n/a | n/a |
| 90 | 17 | 651.0 | 793.0 | -142.0 | 5 | 1.01 |
| 90 | 91 | 539.0 | 680.2 | -141.3 | n/a | n/a |
| 66 | 34 | 711.7 | 571.0 | 140.8 | 7 | 44.4 |
| 10 | 14 | 779.7 | 641.6 | 138.0 | 8 | 57.62 |
| 90 | 34 | 651.4 | 788.4 | -137.0 | n/a | n/a |

Full list: `data/processed/lap_model.json` (120 laps).
