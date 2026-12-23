---
title: 'Retail Sales Performance Analysis'
subtitle: 'UCI Online Retail · Historical transaction analytics'
format:
  html:
    toc: true
    toc-depth: 2
    theme: cosmo
    embed-resources: true
---

# Retail Sales Performance Analysis

## Executive summary

The UCI Online Retail extract contains **541,909 source lines** across **2010-12-01 to 2011-12-09**. After removing 5,268 verified exact duplicate rows, 536,641 lines remain. Positive sale lines total **£10,642,110.80** across 19,960 invoices. Signed cancellation and return or adjustment lines total **£-893,979.73**; these are reported separately from positive sales.
The largest revenue product is **DOTCOM POSTAGE** (£206,248.77; 1.94% of positive sales). The largest market is **United Kingdom** (£9,001,744.09; 84.59%). The highest positive-sales month is **2011-11** (£1,503,866.78).
Customer analysis covers 4,338 distinct customer IDs with valid positive sales. 65.6% have more than one positive-sales invoice in the observed extract. This is repeat purchasing within this historical window, not a general retention or lifetime-value estimate.

## Business question and scope

This project examines sales performance, product and market contribution, identified-customer purchasing, transaction adjustments, and calendar patterns for the UCI Online Retail dataset. It does not estimate profit, inventory availability, customer acquisition cost, or causal campaign effects because the source does not contain the required cost, inventory, marketing, or intervention data.

## Data quality and preparation

- Raw rows: 541,909; columns: 8.
- Exact duplicate rows removed: 5,268. Only rows identical across all source columns are removed.
- Customer IDs missing: 135,080; these lines remain in aggregate analysis when otherwise valid but are excluded from customer-level work.
- Descriptions missing: 1,454; no descriptions are invented.
- Cancellation lines identified by invoice numbers beginning with C: 9,251.
- Other negative-quantity lines not marked as cancellation: 1,336.
- Positive sale lines (quantity and unit price both greater than zero, invoice not marked C): 524,878.
- Other rows, including zero or unusable values: 1,176.

The source has no reliable cancellation-to-original-invoice key. Cancellation and return or adjustment values are therefore kept as signed amounts and reported separately; they are not described as confirmed refunds or matched returns. The source represents a historical extract, so its final month can be incomplete.

## Sales and market performance

Positive sale value is calculated as quantity multiplied by unit price for valid positive sale lines. It totals **£10,642,110.80**. This is a transaction-value measure, not profit. The top 10 markets account for 97.21% of positive sales. Month-to-month movement is descriptive; the extract spans just over one year and treats December 2010 as complete and December 2011 as partial.

## Product performance

The top product by positive sales value is DOTCOM POSTAGE with £206,248.77 (1.94%). ABC groups classify products by cumulative positive-sales revenue share: A through 80%, B through 95%, and C above 95%. These are prioritisation bands, not profit or inventory classifications.
Each stock code receives one band. Rank by positive sales descending, then stock code ascending. Use the highest-revenue non-empty description, breaking ties alphabetically. A covers 794 codes, B 969 and C 2,049. Charges and subsequently cancelled sales remain in scope.

## Customer analytics

Customer metrics use non-missing customer IDs and positive sale lines only. The snapshot date is one day after the final sale date (2011-12-10). RFM scores use tie-preserving percentile bands. Segment assignment uses only R and F. For scoring, recency is reversed so recent customers score higher, while frequency and monetary value score higher with larger values. Cohort retention tracks identified customers with at least one positive sale in subsequent observed months. Right-censoring means later cohorts have fewer observable months.

## Returns, cancellations and reconciliation

There are 9,251 cancellation lines across 3,836 cancellation invoices and 1,336 other negative-quantity lines. Signed adjustment value is **£-893,979.73**. A net transaction-value view is positive sales plus signed adjustments; because the data cannot reliably pair these lines to original sales, it is not a reconciled cash refund or accounting net-sales figure.

### All cleaned transactions

| Class | Lines | Invoices | Negative prices | Signed GBP |
|---|---:|---:|---:|---:|
| cancellation | 9,251 | 3,836 | 0 | -893,979.730 |
| other | 1,176 | 821 | 2 | -22,124.120 |
| return_or_adjustment | 1,336 | 1,336 | 0 | 0.000 |
| sale | 524,878 | 19,960 | 0 | 10,642,110.804 |

All-line signed value is **£9,726,006.95**. The other class includes negative-price entries outside the cancellation subtotal. Invoice counts may overlap. This is an arithmetic reconciliation, not accounting net sales.

## Sensitivity and analytical scope

Merchandise positive sales are £10,245,830.99. Charges remain in financial totals and all-code ABC. Stock code 23843 remains merchandise. Removing the exceptional sale only for sensitivity changes the matched-cutoff comparison from 51.57% to 11.53% (1–9 November versus 1–9 December through 12:50).

1,445 RF Champions generated £6,539,017.86 of identified sales. Monetary scores are descriptive. £1,754,901.91 of sales lacked customer IDs. Month-one retention across complete observations is 23.65% (940 of 3,974). First observed purchase may follow earlier activity outside this extract.

Tuesday leads on sales per observed trading date. Invoice value is assigned to the earliest positive line timestamp. No Saturday transactions were recorded.

Without unique line IDs, duplicate removal is an assumption. Retaining exact repeats gives £10,666,684.54 in positive sales, a difference of £24,573.74. See the duplicate sensitivity output for signed and customer comparisons.

## Statistical analysis

A Kruskal-Wallis test compared positive invoice values across weekdays: H=55.75, p=9.132e-11, epsilon-squared=0.0025. The result is exploratory and does not account for calendar-week clustering or seasonal confounding. The mean positive invoice value is £533.17, with a 2,000-replicate percentile bootstrap 95% interval of £510.18 to £560.29 (seed 2026). Neither result establishes that weekday causes spending differences.

## Recommendations

1. Review the leading products and their availability, pricing, and repeat-purchase patterns before making assortment changes; revenue rank alone does not show margin.
2. Separate the United Kingdom market from smaller markets when planning service levels, because the dataset is geographically concentrated and country totals do not explain shipping or acquisition costs.
3. Investigate the invoice and product lines behind cancellation and adjustment activity; the source does not identify the reason or match every cancellation to an original order.
4. Use the identified-customer cohort and RFM outputs to form retention hypotheses, then validate them with a longer period and campaign or customer-contact data.
5. Improve source capture and controls for customer IDs, descriptions, prices, and invoice corrections, while preserving an audit trail rather than silently dropping exceptions.

## Limitations

The dataset describes a single UK-based non-store retailer over a historical period from 2010 to 2011. It does not include cost, stock, discounts as a separate field, marketing activity, shipping cost, or reliable customer demographics. Missing customer IDs reduce customer-analysis coverage. Sales values are not profit. Negative lines cannot all be interpreted as refunds. The final observed month is incomplete. Findings are descriptive and should not be generalised to other retailers or current market conditions.

## Reproducibility

Run `python scripts/run_analysis.py`. The script downloads the UCI workbook if it is absent, creates local processed data and SQLite-ready outputs, generates figures, and writes this report. Raw and detailed processed transaction files are excluded from Git; source URL, attribution, and exact metric definitions are documented in `docs/`.


## Visual evidence

### Monthly positive sales

![Monthly positive sales revenue](../visuals/01_monthly_sales_revenue.png)

### Product contribution

![Top products by positive sales revenue](../visuals/02_top_products_revenue.png)

### Market contribution

![Top markets by positive sales revenue](../visuals/03_country_sales.png)

### Completed customer cohorts

![Customer cohort retention](../visuals/05_customer_cohort_retention.png)

### Adjustments

![Cancellation and adjustment values](../visuals/07_adjustment_values.png)

## Dataset citation

Chen, D. (2015). *Online Retail* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5BW33. Licensed CC BY 4.0.
