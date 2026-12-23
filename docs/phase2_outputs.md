# Phase 2 CSV import inventory

Use outputs/summary/ for each filename below. data/processed/ contains the same exports for local analysis. All are comma-separated UTF-8 with headers and decimal points. Use encoding 65001, CSV quoting, automatic column discovery and an explicit English locale. The draft product query uses 1252. Six product records contain non-ASCII text. Preserve text codes and invoice identifiers. Use Whole for integers, Fixed for GBP at source precision (three decimals), Decimal for higher precision ratios and averages, and Date or DateTime as specified. Percent columns are percentage points. Divide by 100 before applying a percentage format. Disable summarisation for ranks, IDs, flags, rates, means and helper columns. Empty numeric cells are null. No existing column contracts were removed. New files require separate queries or remapping. Avoid fact-to-fact relationships.

## product_summary.csv

3,812 rows. All positive codes and exclusive ABC bands. Sort by sales descending then code. Key: stock_code. Existing. Keep all eight fields and correct the encoding.

| Column | Import type |
|---|---|
| stock_code | Text |
| description | Text |
| sales_revenue_gbp | Fixed |
| units_sold | Whole |
| invoice_count | Whole |
| revenue_share_pct | Decimal |
| cumulative_revenue_share_pct | Decimal |
| abc_segment | Text |

## product_eligibility.csv

3,958 rows. All cleaned codes, including unverified codes and signed balances. Filter eligible for merchandise. Key: stock_code. New. Use as an audit lookup only.

| Column | Import type |
|---|---|
| stock_code | Text |
| signed_gbp | Fixed |
| description | Text |
| category | Text |
| eligible | Boolean |
| positive_gbp | Fixed |

## product_rankings.csv

3,812 rows. Positive codes with alternative monetary bases and ranks. Sort each rank ascending and filter null ranks. Key: stock_code. New. Use independently or attach by unique code. Avoid summing duplicated amounts from other summaries.

| Column | Import type |
|---|---|
| stock_code | Text |
| signed_gbp | Fixed |
| description | Text |
| category | Text |
| eligible | Boolean |
| positive_gbp | Fixed |
| overall_rank | Whole |
| raw_positive_gbp | Fixed |
| raw_rank | Whole |
| sales_delta_gbp | Fixed |
| sales_delta_pct | Decimal |
| merchandise_rank | Whole |
| sensitivity_gbp | Fixed |
| sensitivity_rank | Whole |
| signed_merchandise_rank | Whole |

## customer_summary.csv

4,338 rows. Identified positive purchasers with revised scores and RF assignments. Key: customer_id. Existing column order. Preserve Power Query repeat_flag step. Historical segment values change.

| Column | Import type |
|---|---|
| customer_id | Text |
| first_purchase | DateTime |
| last_purchase | DateTime |
| frequency | Whole |
| monetary_gbp | Fixed |
| units | Whole |
| recency_days | Whole |
| cohort_month | Date |
| r_score | Whole |
| f_score | Whole |
| m_score | Whole |
| rfm_segment | Text |
| repeat_customer | Boolean |
| snapshot_date | Date |

## segment_summary.csv

5 rows. One RF segment with revised and legacy totals. Key: rfm_segment. New. Comparison only. Do not add current and legacy.

| Column | Import type |
|---|---|
| rfm_segment | Text |
| customers | Whole |
| sales_gbp | Fixed |
| legacy_customers | Whole |
| legacy_sales_gbp | Fixed |

## coverage_country.csv

38 rows. Positive sales and identification coverage per market. Key: country. New. Customer counts overlap.

| Column | Import type |
|---|---|
| country | Text |
| sales_gbp | Fixed |
| identified_gbp | Fixed |
| invoices | Whole |
| identified_invoices | Whole |
| customers | Whole |
| unidentified_gbp | Fixed |
| unidentified_invoices | Whole |
| missing_sales_pct | Decimal |
| invoice_coverage_pct | Decimal |

## coverage_month.csv

13 rows. Positive sales and identification coverage per calendar month. Key: month. New. Last month partial. Customer counts overlap.

| Column | Import type |
|---|---|
| month | Date |
| sales_gbp | Fixed |
| identified_gbp | Fixed |
| invoices | Whole |
| identified_invoices | Whole |
| customers | Whole |
| unidentified_gbp | Fixed |
| unidentified_invoices | Whole |
| missing_sales_pct | Decimal |
| invoice_coverage_pct | Decimal |

## cohort_observations.csv

169 rows. Cohort by age including partial and future cells. Key: cohort_month,months_since_first_purchase. New diagnostic. Preserve missing values.

| Column | Import type |
|---|---|
| months_since_first_purchase | Whole |
| customers | Whole |
| cohort_size | Whole |
| observation_month | Date |
| status | Text |
| retention_pct | Decimal |
| cohort_month | Date |

## cohort_completed.csv

78 rows. Cohort by age for complete observation months only. Key: cohort_month,months_since_first_purchase. New. Map matrix fields by name. Disable percentage totals.

| Column | Import type |
|---|---|
| months_since_first_purchase | Whole |
| customers | Whole |
| cohort_size | Whole |
| observation_month | Date |
| status | Text |
| retention_pct | Decimal |
| cohort_month | Date |

## retention_weighted.csv

12 rows. Eligible counts and weighted retention by age. Key: months_since_first_purchase. New. Use independently of the cohort grid.

| Column | Import type |
|---|---|
| months_since_first_purchase | Whole |
| eligible_cohorts | Whole |
| retained | Whole |
| eligible_customers | Whole |
| retention_pct | Decimal |

## weekday_analysis.csv

6 rows. Observed weekday totals and daily normalisation. Key: weekday. New. Sort by weekday_order. Check for an existing custom order column before substitution.

| Column | Import type |
|---|---|
| weekday | Text |
| sales_revenue_gbp | Fixed |
| invoices | Whole |
| average_invoice_gbp | Decimal |
| observed_dates | Whole |
| mean_daily_gbp | Decimal |
| median_daily_gbp | Decimal |
| units_sold | Whole |
| weekday_order | Whole |

## hourly_analysis.csv

15 rows. Invoice hour with alternative timing and outlier scenarios. Key: hour. New. Sort hour ascending. Compare scenarios, never add them.

| Column | Import type |
|---|---|
| hour | Whole |
| sales_revenue_gbp | Fixed |
| invoices | Whole |
| average_invoice_gbp | Decimal |
| line_time_gbp | Fixed |
| without_event_gbp | Fixed |
| without_top10_gbp | Fixed |
| units_sold | Whole |

## monthly_periods.csv

13 rows. One observed month with completeness flag. Filter complete for trends. Key: month. New. Keep status, recreate month_text and sort by month. Partial growth is null.

| Column | Import type |
|---|---|
| month | Date |
| sales_revenue_gbp | Fixed |
| invoices | Whole |
| customers | Whole |
| average_invoice_gbp | Decimal |
| month_label | Text |
| month_over_month_pct | Decimal |
| status | Text |

## matched_periods.csv

4 rows. Month by comparison window, labelled calendar or clock. Key: month,basis. New. Select one basis. Prior growth is blank.

| Column | Import type |
|---|---|
| month | Date |
| basis | Text |
| through | DateTime |
| positive_gbp | Fixed |
| without_event_gbp | Fixed |
| positive_growth_pct | Decimal |
| without_event_growth_pct | Decimal |

## duplicate_sensitivity.csv

13 rows. Before and after exact duplicate removal per metric. Key: metric. New. Mixed measures, disable grand totals.

| Column | Import type |
|---|---|
| metric | Text |
| before | Decimal |
| after | Decimal |
| delta | Decimal |
| absolute_difference | Decimal |
| change_pct | Decimal |

## exceptional_transactions.csv

2 rows. Line in the investigated pair. Keys are unique for this pair only. Key: invoice_no,stock_code. New. Do not infer a general matching rule.

| Column | Import type |
|---|---|
| invoice_no | Text |
| stock_code | Text |
| invoice_date | DateTime |
| quantity | Whole |
| unit_price | Fixed |
| line_value_gbp | Fixed |
| transaction_type | Text |

## reconciliation_bridge.csv

4 rows. Signed totals by financial class. Key: transaction_type. Existing extract. New import if needed. Distinct invoice counts may overlap.

| Column | Import type |
|---|---|
| transaction_type | Text |
| lines | Whole |
| invoices | Whole |
| negative_price_lines | Whole |
| zero_price_lines | Whole |
| signed_value_gbp | Fixed |
