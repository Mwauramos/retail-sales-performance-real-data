# Retail Sales Performance Analysis

A reproducible analysis of online retail transactions. It measures sales and order activity, identifies concentration across products and markets, describes repeat purchasing, and reconciles signed transaction values with their source classifications.

## Dataset

The UCI **Online Retail** dataset by Daqing Chen contains 541,909 lines for a UK-based online retailer, from 1 December 2010 through 9 December 2011. Attribution and the workbook source are documented in [Dataset source](docs/data_source.md). The dataset is licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [UCI dataset and citation](https://archive.ics.uci.edu/dataset/352/online+retail) · [DOI](https://doi.org/10.24432/C5BW33)

## Architecture and cleaning

1. Python and pandas read the local Excel workbook, preserve text identifiers, convert numeric and date fields, and remove exact duplicates across the source columns. Repeated invoice numbers remain valid. Missing customer IDs are excluded from customer analyses and retained in sales aggregates.
2. The pipeline classifies cancellations by the invoice prefix, other negative quantities by sign and positive sales by positive quantity and price on a non-cancellation invoice. It preserves zero-price and negative-price records in the signed reconciliation.
3. SQLite stores the cleaned rows and analytical summaries. [SQL views](sql/schema.sql), [reconciliation queries](sql/analysis_queries.sql) and the regression suite check agreement across grains.
4. Power BI imports 15 UTF-8 summaries and uses native report visuals and DAX. Charts from unrelated summary tables use separate filter contexts. The [HTML dashboard](reports/retail_sales_dashboard.html) is a standalone interactive companion built from the same outputs. The [analysis report](reports/retail_sales_analysis.md) covers the statistical exploration and audit.

## Verified findings

| Metric | Result |
|---|---:|
| Positive sales | £10,642,110.80 |
| Positive invoices | 19,960 |
| Positive units | 5,572,420 |
| Signed transaction value | £9,726,006.95 |
| Eligible merchandise sales | £10,245,830.99 |
| Positive stock codes / eligible merchandise codes | 3,812 / 3,796 |
| A / B / C stock codes | 794 / 969 / 2,049 |
| A-class positive sales share | 79.98% |
| UK share of positive sales | 84.59% |
| Known / repeat customers | 4,338 / 2,845 |
| Repeat rate | 65.58% |
| Sales without customer IDs | 16.49% |
| Invoices with customer identification | 92.85% |
| Weighted month-one retention | 23.65% |
| Cancellation value ratio | 8.40% |
| Complete months | 12 |

Thursday led cumulative weekday sales. Tuesday led average sales per observed trading date. There were 305 observed trading dates and 38 markets. The 10:00 hour led overall and 12:00 led after excluding the ten largest positive invoices.

### ABC, RF and retention

- ABC uses one row per stock code, a deterministic canonical description and positive sales ranked descending with code as the tie-breaker. The cumulative 80% and 95% thresholds assign exclusive classes. The ABC population includes all positive stock codes. Merchandise ranking uses a separate eligibility rule.
- RF segmentation scores unique identified customers on recency and invoice frequency, preserving ties. Monetary value is reported and scored for context. Champions account for 1,445 customers and £6,539,017.86 of known-customer positive sales.
- Completed-period cohort retention follows first-purchase cohorts by month since acquisition. Unobserved and incomplete cells remain blank. Weighted month one uses 940 retained customers over 3,974 eligible customers. The matrix suppresses aggregate percentage totals.

### Signed reconciliation and sensitivity

Positive sales of £10,642,110.80, cancellations of −£893,979.73, zero-value negative-quantity adjustments, and other signed entries of −£22,124.12 reconcile to £9,726,006.95 at reported precision. The 3,836 cancellation invoices and 9,251 cancellation lines are category-specific. Invoice counts can overlap between categories.

An exceptional December sale contributed £168,469.60 in December and has an apparent reversal 12 minutes later. It remains in positive sales and merchandise ranking. At the 12:50 cutoffs on day nine, November was £420,786.94 and December was £637,790.33, a 51.57% change. Excluding the sale from the sensitivity scenario gives £469,320.73 and 11.53% growth. Weekday mix and the partial period affect interpretation.

Removing 5,268 exact duplicate lines reduced positive sales by £24,573.74 (0.23%), signed value by £21,740.98 and units by 15,956. The 19,960 positive invoices and 4,338 identified positive customers were stable.

## Power BI dashboard

![Executive Overview](visuals/dashboard/01-Executive-Overview.png)
![Sales Patterns](visuals/dashboard/02-Sales-Patterns.png)
![Product Performance](visuals/dashboard/03-Product-Performance.png)
![Geographic Performance](visuals/dashboard/04-Geographic-Performance.png)
![Customer Analytics](visuals/dashboard/05-Customer-Analytics.png)
![Cancellations and Adjustments](visuals/dashboard/06-Cancellations-and-Adjustments.png)

The Power BI dashboard is available here as six page images. For an interactive version using aggregated data, open the [HTML companion](reports/retail_sales_dashboard.html). The Power BI operating notes describe the private model and its refresh requirements. [Power BI operating notes](powerbi/dashboard_spec.md) · [Release scope](docs/release.md)

## Reproduce

Run from the repository root in an isolated environment. The CI workflow records the supported Python version.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/run_analysis.py
.\.venv\Scripts\python.exe reports/build_dashboard_preview.py
.\.venv\Scripts\python.exe -m pytest -q
```

On macOS or Linux use `.venv/bin/python` and use Power BI Desktop on Windows for the PBIX. The script downloads the official workbook when missing, records its SHA-256 and builds the SQLite database and CSVs. Use the [notebook](notebooks/01_online_retail_analysis.ipynb) for a guided analysis. See the [metric definitions](docs/metric_definitions.md), [data dictionary](docs/data_dictionary.md) and [output schemas](docs/phase2_outputs.md) for grain, format and import details.

## Limitations

The dataset describes one retailer during a historical period. December 2011 ends on day nine. Country customer counts overlap and cannot be added. Missing customer identifiers constrain segment and retention comparisons. Signed value is the sum of line quantities multiplied by price. The source does not establish recognised revenue, cash collected, margins, inventory, acquisition cost or causal effects. Weekday tests are exploratory. A cancellation may lack a reliable link to its original sale.
