-- Monthly positive sales and invoice volume
SELECT * FROM vw_monthly_sales;

-- Leading products by positive sales value
SELECT stock_code, description, positive_sales_revenue_gbp, units_sold, invoice_count
FROM vw_product_sales
ORDER BY positive_sales_revenue_gbp DESC, stock_code
LIMIT 20;

-- Market contribution; source country is customer residence, not shipping destination
SELECT country, positive_sales_revenue_gbp, invoice_count, identified_customer_count
FROM vw_country_sales
ORDER BY positive_sales_revenue_gbp DESC;

-- Cancellations and other negative quantity adjustments remain separate
SELECT * FROM vw_adjustments;

-- Identified-customer purchase frequency from positive sale lines
SELECT customer_id,
       COUNT(DISTINCT invoice_no) AS positive_sales_invoices,
       ROUND(SUM(line_value_gbp), 2) AS positive_sales_value_gbp,
       MIN(invoice_date) AS first_observed_purchase,
       MAX(invoice_date) AS latest_observed_purchase
FROM vw_positive_sales_lines
WHERE customer_id IS NOT NULL
GROUP BY customer_id
ORDER BY positive_sales_value_gbp DESC;

-- One row per positive stock code. Do not round before applying the thresholds.
SELECT stock_code, description, revenue_mills / 1000.0 AS revenue_gbp,
       revenue_share_pct, cumulative_revenue_share_pct, abc_segment
FROM vw_product_abc ORDER BY revenue_mills DESC, stock_code;

SELECT * FROM vw_signed_bridge ORDER BY transaction_type;

SELECT ROUND(SUM(signed_value_gbp), 2) AS all_line_signed_gbp FROM vw_signed_bridge;

SELECT invoice_no, invoice_date, description, quantity, unit_price, line_value_gbp
FROM cleaned_transactions WHERE unit_price < 0 ORDER BY invoice_date;

-- Phase 2. Each rank is within its own population.
SELECT * FROM vw_retail_metrics;
SELECT stock_code, description, positive_gbp, merchandise_rank, sensitivity_rank,
       signed_gbp, signed_merchandise_rank
FROM product_rankings WHERE eligible=1 ORDER BY merchandise_rank;
SELECT * FROM vw_completed_months ORDER BY month;
SELECT * FROM vw_weighted_retention ORDER BY months_since_first_purchase;
SELECT * FROM segment_summary ORDER BY customers DESC;
SELECT * FROM weekday_analysis ORDER BY weekday_order;
SELECT * FROM duplicate_sensitivity ORDER BY metric;
