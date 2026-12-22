# Which payments should an analyst check first?

For a fixed queue of 1,000 synthetic payments and 100 review slots per day, compare two rankings. One selects the highest scores from the sandbox Random Forest. The other selects the largest payment amounts. Both review the same number of transactions.

## Test result

| Seven test days | Random Forest | Largest payments first |
| --- | ---: | ---: |
| Total reviews | 700 | 700 |
| Labelled fraud cases found | 169 | 139 |
| False alerts | 531 | 561 |
| Missed cases | 354 | 384 |
| Precision | 24.1% | 19.9% |
| Recall | 32.3% | 26.6% |

The forest found 30 more positives in 700 reviews, a 4.3 percentage point increase in precision before rounding. The two lists shared 338 reviews. On day 10, the amount rule found 20 cases and the model found 18. Investigate these misses before considering a change to the simulator. The experiment measures case count, and does not estimate financial loss prevented.

## Validation trade-off

| Reviews per day | Weekly reviews | Model found | Largest first found | Model precision | Model recall |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 25 | 175 | 57 | 32 | 32.6% | 11.1% |
| 50 | 350 | 112 | 64 | 32.0% | 21.9% |
| 100 | 700 | 170 | 123 | 24.3% | 33.2% |
| 200 | 1,400 | 263 | 207 | 18.8% | 51.4% |

Increasing the validation budget from 100 to 200 costs 700 additional reviews over seven days and finds 93 additional labelled cases. That is about 7.5 additional reviews per extra positive. Choosing a budget depends on the available staff and the cost of missed and false alerts.

## What the numbers mean

- The original sandbox trainer generates 16,000 observations. The stratified split uses 11,200 training, 2,400 validation and 2,400 test rows. Its classification threshold and confusion matrix remain separate from the new ranking study.
- The study draws 14,000 more observations with new seeds from the same synthetic generator. Each day is an independent batch. The original source CSV has no reliable per-payment dates for that study. These batches represent an assumed workload and cannot demonstrate future performance, concept drift or generalization to real accounts.
- Days 1–7 are for exploration. Days 8–14 use the fixed 100-review budget. Grouping by day never exposes the label to the ranking query. On equal scores a deterministic random key breaks ties.
- The forest uses amount, typical amount, transaction frequency, hour, recipient novelty and amount divided by typical amount. Only the simulated outcome is used for evaluation. The UPI simulator combines different models and policy rules. Neither PaySim nor real customer transactions were used in this experiment.
- The data generator encodes the same patterns used for training. An external dataset with an independent labelling process and a chronological split would make a stronger next evaluation.

## Reproduce locally

From the project root with the backend environment ready, stop any running API and run the following in PowerShell.

```powershell
.\backend\.venv\Scripts\python.exe ml\train_sandbox.py
```

The script regenerates the six-feature model and its JSON metrics under backend/models. By default it creates backend/models/review_lab.sqlite3. The SQLAlchemy job replaces rows for the same experiment ID in a transaction. A failed insertion rolls back the replacement. Separate run IDs can coexist. The refresh is a full rebuild of one synthetic experiment. Run one writer at a time.

To use PostgreSQL, set REVIEW_DATABASE_URL to a private SQLAlchemy connection string using the postgresql+psycopg driver in the same PowerShell session. Use a dedicated research database with permission to create the two experiment tables. The job never loads your payment or case data. Leave the variable unset to use SQLite. Restart the application after training. Rebuild the offline HTML with `npm run build:review` inside frontend.

The saved reports in the ZIP are snapshots of this run. The running API exports the newly generated counts. Open ML Research and export each desired limit again after changing the experiment.

## SQL checks

Read ml/review_capacity.sql to see the two ROW_NUMBER windows. The script groups rows by cohort, simulated day and budget. Compare the aggregates using this query on either database.

```sql
SELECT cohort, budget, COUNT(*) AS days, SUM(transactions) AS payments,
       SUM(reviews) AS reviewed, SUM(fraud_cases) AS positives,
       SUM(model_found) AS found, SUM(amount_found) AS baseline_found,
       SUM(model_found - amount_found) AS extra_cases,
       ROUND(100.0 * SUM(model_found) / NULLIF(SUM(reviews), 0), 1) AS precision_pct,
       ROUND(100.0 * SUM(model_found) / NULLIF(SUM(fraud_cases), 0), 1) AS recall_pct
FROM fs_review_daily
WHERE run_id = 'sandbox-forest-v1'
GROUP BY cohort, budget
ORDER BY cohort, budget;
```

## Power BI

1. Import reports/test_synthetic.csv using **Get data → Text/CSV**. Rename the table **Reviews**. All columns except cohort should be whole numbers.
2. Create the measures below separately using **New measure**. Format Precision and Recall as percentages with one decimal.
3. Use day_no on a clustered column chart with the sums of model_found and amount_found as the two series. Add cards for Extra Cases, False Alerts, Precision and Recall.
4. Check that the four cards read 30, 531, 24.1% and 32.3%. In the validation file the same transactions repeat at four budgets. Always filter to one budget or group by budget to avoid double counting.

```dax
Extra Cases = SUM(Reviews[model_found]) - SUM(Reviews[amount_found])

False Alerts = SUM(Reviews[reviews]) - SUM(Reviews[model_found])

Precision = DIVIDE(SUM(Reviews[model_found]), SUM(Reviews[reviews]))

Recall = DIVIDE(SUM(Reviews[model_found]), SUM(Reviews[fraud_cases]))
```

The FastAPI endpoints are GET /api/model/metrics for the research report and GET /api/ml/review-capacity.csv?cohort=test&budget=100 for the aggregate export. Both contain synthetic results. The separate export of individual transactions requires an administrator login.
