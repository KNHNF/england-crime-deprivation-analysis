# WORKLOG (branch cloud/crime-20261127)

1. Read README, docs 03, 05, 07, 08, 10, 16, src/train_model.py, src/estimate_gm_crime_rate.py.
2. Raw police.uk archive and IoD file are not in the repo (gitignored), so the Spark run and Parquet-based figures could not be re-run.
3. Added src/reproduce_check.py: recomputes derived numbers from committed JSON. Ran: 17 of 17 pass.
4. Added src/stats_checks.py (Moran's I, bootstrap effect sizes, Holm, grouped-by-LAD CV, Greater Manchester exclusion). NOT run, needs processed Parquet. Only helper functions tested.
5. Added tests/test_checks.py.
6. Rewrote README (numbers unchanged, GM wording fixed). Unfinished: docs/17 review (findings are in CLOUD-REPORT-crime.md).
