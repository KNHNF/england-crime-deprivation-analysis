# Cloud report: crime deprivation review (27 Nov 2026) Draft, check

## Changed
- Added src/reproduce_check.py, src/stats_checks.py, tests/test_checks.py, WORKLOG.md. No reported result, figure or doc was edited.

## Reproduced (from committed JSON only)
- Confusion matrices reproduce every accuracy, precision, recall and F1 in the README. Decile table is monotonic and 540.3 / 112.9 = 4.79. GM nearest-neighbour mean 362.6 and gap 212x match docs/16. 17 of 17 checks pass.

## Could not verify
- Spark output, decile table, maps, trend and category figures: raw data is not in the repo. stats_checks.py is written but has never been run on real data.

## Statistical issues found (reported numbers left unchanged)
1. Greater Manchester (830 LSOAs, rates near 0 because the data is missing) is still inside the decile chart and the hotspot model. It is deprived, so it drags down low-decile averages (the 4.8x gap is likely understated) and adds false "not hotspot" labels. Exclusion sensitivity is in stats_checks.py.
2. README says "about 200x" for GM. docs/16 gives 212x (nearest neighbour) and 275x (regression). README should say 212x to 275x.
3. Random 75/25 LSOA split with spatially clustered data leaks neighbours across the split, so test scores are optimistic. No Moran's I reported. Grouped-by-local-authority CV is in stats_checks.py.
4. Ecological fallacy: findings are about areas, not people. Wording in docs mostly says association, keep that.
5. Decile means are unweighted means of a heavily skewed rate (max 19,159). Medians and bootstrap CIs are missing.
6. Single seed, single split, no CIs: "health outranks employment" (0.090 vs 0.086, Gini importance, correlated features) is not supported.
7. Regression holdout R2 0.23: the 503 per 1,000 estimate is weak, docs already say so. Nearest-neighbour is the better evidence.
8. Multiple testing: no hypothesis tests were run, so nothing to correct. Holm helper added for any adjacent-decile tests.
9. Threshold (75th percentile) is computed on all rows before the split, and includes GM.
10. Overall IMD score contains a crime domain (9.3%), already acknowledged.
11. figures/gm_crime_rate_estimate.json holds local Windows paths. Check before keeping public. requirements.txt pins unused streamlit and folium.

## Needs Karan's decision
- Run src/stats_checks.py locally with the Parquet and decide whether to publish the GM-excluded numbers.
- README rewritten; docs/17 not written (credit). docs/ are coursework text and untouched.
