# Metric definitions

| Metric | Definition | Interpretation boundary |
| --- | --- | --- |
| Positive sales revenue | Sum of `quantity × unit_price` for rows classified as `sale`. | Transaction value, not profit or cash received. |
| Invoice count | Distinct invoice number among positive-sale lines. | Excludes cancellation invoices and invoices with no valid positive-sale lines. |
| Average invoice value | Positive sales revenue divided by positive-sales invoice count. | Sensitive to wholesale orders and skew. |
| Adjustment value | Signed sum of line value for cancellation and other negative-quantity classes. | Not a confirmed refund amount or accounting net-sales figure. |
| Sales after classified adjustments | Positive sales revenue plus signed adjustment value. | A descriptive arithmetic reconciliation; source rows cannot all be paired to original orders. |
| Product revenue contribution | Product positive sales value divided by total positive sales value. | Does not account for cost, margin, or inventory. |
| Country contribution | Country positive sales value divided by total positive sales value. | Country is the source customer residence label, not shipping destination. |
| Identified customers | Distinct non-missing customer IDs with at least one positive sale. | Understates customer count when IDs are missing. |
| Repeat customer | Identified customer with more than one distinct positive-sales invoice in this extract. | Not a long-term retention or loyalty measure. |
| RFM | Recency, frequency and monetary values scored by tied mid-percentiles. Only R and F define segments. | Relative to this extract and its snapshot date; not a validated marketing segment. |
| Cohort retention | Share of identified customers in a first-purchase month with a positive-sales invoice in each subsequent complete month for the main analysis. | Right-censored for later cohorts and limited to this historical window. |
| Weekday test | Kruskal-Wallis test of positive invoice values grouped by weekday. | Exploratory; it does not account for calendar-week clustering or seasonal confounding. |

## Product identity and contribution

One positive-sales stock code is one product for this analysis, including charge codes.
Sum all its positive lines and count distinct invoices across descriptions. The displayed
name is the non-empty description with the most positive revenue for the code, with
alphabetical (binary) tie-breaking. Leave the description missing if none is recorded.
Sort codes by total revenue descending and then by code ascending. Assign the entire
code using its end-of-row cumulative contribution. A ends at 80% inclusive, B at
95% inclusive and C takes the rest. The code crossing a boundary enters the next
band. Use integer thousandths of GBP before rounding for display. These are
contribution bands, independent of any merchandise-only ranking exclusions.

## Signed transaction bridge

The two-row adjustment_summary covers cancellations and other negative quantities.
The four-row reconciliation_bridge additionally counts sales and other entries.
Sum signed values once across all classes for the all-line total. Do not add class
invoice counts as a global distinct count. All amounts use the deduplicated extract.

In this extract positive sales of £10,642,110.804 less £893,979.730 of cancellations
and £0.000 of other negative quantities leave £9,748,131.074. All 1,336 non-cancellation
negative-quantity lines have zero prices. The other class has 1,174 zero-price lines
and two negative-price entries, A563186 and A563187, both labelled Adjust bad debt,
at 14:51 and 14:52 on 12 August 2011. Each records −£11,062.06. Both remain included,
giving £9,726,006.954 across all cleaned lines. This is neither settled cash nor
audited accounting revenue.

## December 2011 sensitivity

One December sale contributed £168,469.60. An equal negative entry followed 12 minutes later. Matching product, quantity and price suggest a reversal. The pair nets to zero. The source does not establish a universal matching key.

The sale remains in positive revenue and ABC. It accounts for 26.41% of December's
£637,790.33 positive sales. Against £452,457.93 for 1–9 November, the observed increase
is 40.96%. Omitting only the sale for a sensitivity comparison yields £469,320.73,
up 3.73%. The December extract ends at 12:50 on 9 December. Weekday mix differs,
so neither comparison measures full-month growth. December signed value across
all classes is £432,701.06.

## Phase 2 reporting contract

All currency is nominal GBP at recorded line value. Positive sales require a non-C
invoice, positive units and positive unit price. Financial totals include service
codes. Signed Transaction Value includes every cleaned quantity times price, even
negative prices. Neither measure represents recognised accounting revenue, profit
or cash collected. Report amounts to pennies only after aggregation.

| Metric | Rule |
|---|---|
| Cancellation Value | Signed sum for invoice numbers beginning C, taking precedence over other classifications. |
| Cancellation Value Ratio | Absolute cancellation value divided by positive sales. This is a value ratio, not invoice incidence. |
| Other Signed Entries | Signed remainder after sales, C entries and non-C negative quantities. |
| Negative-Quantity Adjustments | Non-C lines with negative quantity regardless of price. |
| Positive Invoices | Distinct invoice numbers with qualifying positive lines. |
| Repeat Customer Rate | Customers with more than one distinct qualifying invoice divided by all identified positive purchasers. |
| Average Customer Value | Identified positive sales divided by distinct identified positive purchasers. |
| Average Orders per Customer | Mean distinct positive invoice count per identified customer. |
| Units Sold | Positive sale quantities including service codes. |
| Countries Served | Distinct country labels on positive sales. This is recorded customer geography. |
| Merchandise Sales | Positive sales on eligible stock codes only. |
| Product Revenue Contribution | Stock-code positive sales divided by all positive sales, including charges. |
| Cohort Retention Rate | Distinct active IDs divided by the original cohort size at a given month offset. Weight across eligible cohorts by dividing summed counts by summed cohort sizes at the same offset. |

### Eligibility and ranking

Explicit exclusions in scripts/analytical_consistency.py take precedence over product names.
POST and DOT are postage, C2 and 23444 carriage, 23574 packing, M manual charges, D discounts,
B bad debt, BANK CHARGES bank charges, AMAZONFEE marketplace fees, CRUK commission and S
samples. GIFT_0001_* and 22016 are vouchers. Samples are excluded as a policy choice because
their code does not identify a retail item. Named positive codes outside this list are treated
as merchandise, including PADS, party bags and DCGS physical products. This is a reviewed
extract-specific rule, not an authoritative product catalogue. Recheck new codes on refresh.
Do not exclude a physical code because a stock-adjustment description contains a service word.
Unclassified codes without a positive canonical name are unverified. Preserve their signed
amounts in the financial bridge and exclude them from merchandise ranking pending review.

Use merchandise_rank for the primary product chart. Rank one is highest. Ties break by ascending
code. overall_rank and ABC cover all positive codes. sensitivity_rank removes only the sale on
the exceptional sale, excluding codes left with no positive amount from that ranking. signed_merchandise_rank
uses every cleaned line for eligible codes, including zero and negative contributions. No invoice
matching, refund verification or margin inference is implied. The event identifiers select a
documented case study. All amounts and ranks are calculated.

### Customer methods

Assign an invoice to identified coverage if it has an identified positive line. No positive
invoice mixes known and unknown IDs in this extract. Sales coverage is measured at line level.
Unknown IDs contribute to company sales but never to RF or cohorts. Month and country customer
counts cannot be added. ID coverage differs by period and market and can bias comparisons.

Calculate R from days since last positive purchase at midnight on the day after the latest
positive date. F counts distinct positive invoices. M sums positive value to thousandths.
No cancellation offsets reduce these positive measures. For each dimension order worst to best
(reverse chronological age for R). Set p = (number worse + half the number tied) / population.
Score = ceiling(4p). Boundaries 25%, 50% and 75% enter the lower band. Ties stay together,
so band sizes differ. The compatibility field rfm_segment holds RF labels. Test in order:
R and F at least 3 gives Champions, remaining F at least 3 gives At risk, remaining R at
least 3 gives Recent customers, remaining F equal to 1 gives Occasional customers, and all
others are Established customers. M is descriptive. Legacy columns reproduce first-rank
quartiles for comparison only. Never add legacy to current figures.

### Cohorts, time and duplicate sensitivity

First observed positive purchase can follow pre-extract activity (left censoring). Later cohorts
lack future follow-up (right censoring). A true observed empty cell is zero. Future counts and
rates are null. The diagnostic grid includes partial observations, while the completed view
excludes them. Month zero is a baseline, not a return. Never sum percentages across cohorts
or pool offsets. Eligibility changes with age.

Under the documented extract boundaries December 2010 through November 2011 are complete.
December 2011 is partial. This says nothing about missing days inside the source. Use
monthly_periods with status complete or vw_completed_months. The old monthly_sales file is
retained for compatibility only. Use the earliest positive-line timestamp to allocate a whole
invoice to a date and hour. line_time_gbp assigns each line separately. Average and median
weekday sales use only observed positive dates, including the partial last day. Saturday has
no observations. without_top10_gbp removes the ten biggest positive invoices globally for
sensitivity. The matched clock window is inclusive to the final recorded minute in each
month and does not control for weekday mix.

The source lacks unique line IDs. Exact matching on all eight original fields before any
normalisation is an assumption. The baseline retains all raw lines with the same transaction
rules. After minus before gives signed change. Percent change divides by absolute before,
leaving a zero baseline blank. Removing exact repeats cannot change first or last timestamps
or distinct invoice membership. Monetary scores can change. Use raw_rank and overall_rank
to assess the ranking effect.
