# Data dictionary

## Source fields

| Source field | Project field | Type | Meaning | Notes |
| --- | --- | --- | --- | --- |
| `InvoiceNo` | `invoice_no` | Text | Invoice or transaction identifier | A leading C marks a cancellation in the UCI description. |
| `StockCode` | `stock_code` | Text | Product identifier | Preserved as text to retain codes and leading zeroes. |
| `Description` | `description` | Text | Product description | Missing descriptions remain missing. |
| `Quantity` | `quantity` | Numeric | Number of units on a transaction line | Negative values are retained and classified. |
| `InvoiceDate` | `invoice_date` | Datetime | Time the transaction was generated | Parsed day first from the supplied workbook. |
| `UnitPrice` | `unit_price` | GBP numeric | Unit selling price | Zero and negative values are investigated, not silently changed. |
| `CustomerID` | `customer_id` | Nullable identifier | Customer number | Missing IDs are retained in aggregate sales but excluded from customer metrics. |
| `Country` | `country` | Text | Customer country | Source country label; not a shipping-destination field. |

## Derived fields

| Field | Definition |
| --- | --- |
| `transaction_type` | `cancellation` when invoice starts with C; else `return_or_adjustment` when quantity is negative; else `sale` when quantity and price are positive; otherwise `other`. |
| `line_value_gbp` | `quantity × unit_price`, preserving the sign; missing inputs remain missing. |
| `invoice_month` | Calendar month derived from `invoice_date`. |
| `invoice_date_date` | Midnight-normalized date from `invoice_date`, for reliable Power BI date relationships. |
| `invoice_year` | Calendar year derived from `invoice_date`. |
| `invoice_weekday` | Weekday name derived from `invoice_date`. |
| `invoice_hour` | Hour of day derived from `invoice_date`. |
| `abc_segment` | Product contribution segment from cumulative positive-sale revenue: A through 80%, B through 95%, C above 95%. |
| `recency_days` | Days from the customer's last positive-sale invoice to the snapshot date. |
| `frequency` | Distinct positive-sale invoice count per non-missing customer ID. |
| `monetary_gbp` | Sum of positive-sale line values per non-missing customer ID. |

## Key output tables

- `cleaned_transactions.csv`: prepared source lines, including classified cancellations, adjustments, and other records.
- `sales_lines.csv`: lines classified as positive sales.
- `invoice_summary.csv`: one row per positive-sales invoice.
- `product_summary.csv`, `country_summary.csv`: contribution and volume summaries.
- `customer_summary.csv`, `cohort_retention.csv`: identified-customer views using positive sales only.
- `adjustment_summary.csv`: signed amount, line count, and invoice count by adjustment class.
- `date_dimension.csv`: continuous date calendar for BI models.

## Phase 2

See [CSV import inventory](phase2_outputs.md) for row counts, grain, types, keys and compatibility. The retained rfm_segment column describes RF membership. Use cohort_completed for completed retention.
