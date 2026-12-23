# Project charter

## Business problem

An online retailer needs an evidence-based view of sales performance, product and market contribution, customer purchasing patterns, and transaction adjustments. This project uses the UCI Online Retail historical transaction extract to demonstrate a reproducible analytical workflow.

## Objectives

1. Audit the transaction records and document the effect of missing and unusual values.
2. Build a reproducible, auditable preparation process that preserves source data.
3. Measure positive sales, invoice activity, products, markets, and identified-customer behaviour.
4. Separate cancellations and other negative-quantity adjustments from positive sales.
5. Use Python, SQLite, statistical methods, and Power BI to communicate results.
6. Provide practical recommendations bounded by the data and its limitations.

## Analytical questions

- How do positive sales and invoice counts change by month, weekday, and hour?
- Which products and countries contribute most to positive sales value?
- How concentrated is product revenue, and how do products group under an ABC revenue contribution rule?
- What do identified customer recency, frequency, monetary value, repeat purchasing, and observed cohort retention look like?
- How many cancellation and other adjustment lines occur, and what signed value do they represent?
- Are invoice values distributed differently across weekdays in this historical extract?

## Scope and metric boundaries

The project measures transaction value in GBP. It does not estimate profit, inventory availability, customer lifetime value, marketing return, shipping cost, or causal campaign effects because the source does not contain the fields needed for those claims. Positive sales use positive quantity and positive unit price on invoices that do not begin with `C`. Invoice numbers beginning with `C` are classified as cancellations. Other negative-quantity lines are classified separately as returns or adjustments. These rules are operational classifications, not proof of accounting treatment.

## Source and period

UCI Online Retail, DOI [10.24432/C5BW33](https://doi.org/10.24432/C5BW33), covers transactions from 1 December 2010 to 9 December 2011 in the source publication. The final observed month may be incomplete. The dataset is licensed CC BY 4.0; attribution is required.

## Intended audience

Hiring teams and data practitioners reviewing project scope, data-quality decisions, analytical code, SQL, visual communication, and business interpretation.
