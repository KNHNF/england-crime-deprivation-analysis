# England Crime and Deprivation Analysis

UWE Bristol, Big Data module coursework. The code in this repository is my own.

GitHub: [KNHNF/england-crime-deprivation-analysis](https://github.com/KNHNF/england-crime-deprivation-analysis) (renamed from the working repo name `bigdata-crime-deprivation-spark`).

## What this is

A distributed Big Data pipeline that tests whether area deprivation is associated with crime across England, and whether deprivation features can predict crime levels at small-area (LSOA) level.

This is a national-scale rebuild of an earlier prototype (`bigdata-crime-deprivation`), which used pre-aggregated crime tables of about 25,000 rows and was marked down for not being genuinely big data. That prototype is kept for reference and is not reused here. This version processes the full street-level police.uk archive (June 2023 to May 2026, 17.8 million individual crime records) with Apache Spark, stores processed output in MongoDB, and trains a machine learning model to predict crime hotspots from deprivation features.

## What I built

I built the Spark pipeline end to end, loaded the output into MongoDB, and wrote the query behind the headline chart. Two findings are mine specifically:

- Deprivation and crime rate move together across all ten IoD deciles, no exceptions, a 4.8x gap between the most and least deprived areas.
- Greater Manchester's crime data is missing from the archive entirely, not genuinely low. I confirmed this during EDA, then corrected it two independent ways, nearest-neighbour matching against similar areas and a random forest model, landing at a 212x gap (nearest neighbour) and a 275x gap (regression), see `docs/16_gm_crime_rate_estimate.md` (`src/estimate_gm_crime_rate.py`, `docs/16_gm_crime_rate_estimate.md`).

![Bar chart of average crimes per 1,000 residents in each deprivation decile, falling from about 540 in the most deprived tenth of areas to about 113 in the least deprived](figures/average_crime_rate_by_iod2025_decile.png)

Average crimes per 1,000 residents by IoD 2025 deprivation decile (1 is most deprived), June 2023 to May 2026. The rate falls at every step, from about 540 to about 113.

## Question

Is small-area deprivation (IoD 2025, LSOA level) associated with recorded crime in England, and can deprivation features flag high-crime areas?

## Data

- police.uk street-level archive, June 2023 to May 2026: 17,837,130 raw rows, 16,249,125 after cleaning and filtering to English LSOAs.
- IoD 2025 File 7: scores, deciles and population by LSOA.
- Output: 32,944 LSOA rows, 74 unmatched to the IoD table. Rates are 3-year cumulative crimes per 1,000 residents, not monthly.
- Raw data is not in the repo (see `data/README.md`).

## Method

Spark cleans, joins on LSOA code and aggregates; output goes to MongoDB (`docs/04_mongodb.md`). Hotspot = top quartile of crime rate (335.1 per 1,000). Logistic regression and random forest use 15 deprivation and population features on a random 75/25 split.

## Findings (as reported, unchanged)

Average crime rate per 1,000 falls at every IoD decile, from 540.3 (most deprived) to 112.9 (least deprived), a 4.8x gap.

| Model | Accuracy | Hotspot precision | Hotspot recall | Hotspot F1 |
|---|---|---|---|---|
| Logistic regression | 0.804 | 0.578 | 0.798 | 0.670 |
| Random forest | 0.820 | 0.700 | 0.487 | 0.575 |

Greater Manchester Police is absent from the archive, so its 830 LSOAs show about 1.8 per 1,000 against about 294 elsewhere. Estimates of what it should be: 212x higher (nearest-neighbour) and 275x higher (regression, holdout R2 0.23, so weak). More in `docs/07_results.md` and `docs/16_gm_crime_rate_estimate.md`.

![Crime rate by small area](figures/crime_rate_lsoa_map.png)

## Limits

- Association at area level only. It says nothing about individuals (ecological fallacy) and nothing about cause.
- Recorded crime, not committed crime. Resident-based rates overstate risk in city centres and transport hubs.
- The Greater Manchester LSOAs (missing data, near-zero rates) are still in the decile averages and in the hotspot model. This likely understates the 4.8x gap and adds wrong "not hotspot" labels.
- Random LSOA split with spatially clustered data: test scores are probably optimistic. No spatial autocorrelation test was reported.
- Decile means are unweighted means of a skewed rate, with no confidence intervals. Feature importance comes from one seed and one split.
- The overall IoD score contains a crime domain (9.3% weight).
- England only. Single-machine Spark.

Checks added on this branch: `src/stats_checks.py` (needs the processed Parquet, not yet run), `src/reproduce_check.py` (no data needed), `tests/`. See `CLOUD-REPORT-crime.md`.

## Reproduce

```bash
pip install -r requirements.txt pytest scipy
python src/reproduce_check.py          # reported numbers vs committed JSON
python -m pytest tests
python src/spark_pipeline.py           # needs raw data, Java 11 or 17
python src/train_model.py
python src/stats_checks.py             # spatial and sensitivity checks
```

Copy `.env.example` to `.env` first. Project documentation is in `docs/`, code in `src/`.
