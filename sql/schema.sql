CREATE INDEX IF NOT EXISTS idx_cleaned_invoice_no ON cleaned_transactions(invoice_no);
CREATE INDEX IF NOT EXISTS idx_cleaned_invoice_date ON cleaned_transactions(invoice_date);
CREATE INDEX IF NOT EXISTS idx_cleaned_customer_id ON cleaned_transactions(customer_id);
CREATE INDEX IF NOT EXISTS idx_cleaned_stock_code ON cleaned_transactions(stock_code);

DROP VIEW IF EXISTS vw_positive_sales_lines;
CREATE VIEW vw_positive_sales_lines AS
SELECT invoice_no, stock_code, description, quantity, invoice_date, unit_price,
       customer_id, country, line_value_gbp
FROM cleaned_transactions
WHERE transaction_type = 'sale';

DROP VIEW IF EXISTS vw_monthly_sales;
CREATE VIEW vw_monthly_sales AS
SELECT substr(invoice_date, 1, 7) AS invoice_month,
       ROUND(SUM(line_value_gbp), 2) AS positive_sales_revenue_gbp,
       COUNT(DISTINCT invoice_no) AS invoice_count,
       COUNT(DISTINCT customer_id) AS identified_customer_count
FROM vw_positive_sales_lines
GROUP BY substr(invoice_date, 1, 7)
ORDER BY invoice_month;

DROP VIEW IF EXISTS vw_country_sales;
CREATE VIEW vw_country_sales AS
SELECT country,
       ROUND(SUM(line_value_gbp), 2) AS positive_sales_revenue_gbp,
       COUNT(DISTINCT invoice_no) AS invoice_count,
       COUNT(DISTINCT customer_id) AS identified_customer_count
FROM vw_positive_sales_lines
GROUP BY country
ORDER BY positive_sales_revenue_gbp DESC;

DROP VIEW IF EXISTS vw_product_abc;
DROP VIEW IF EXISTS vw_product_sales;
CREATE VIEW vw_product_abc AS
WITH positive AS (
    SELECT *, CAST(ROUND(unit_price * 1000) AS INTEGER) * quantity AS mills
    FROM vw_positive_sales_lines
), names AS (
    SELECT stock_code, description,
           ROW_NUMBER() OVER (PARTITION BY stock_code ORDER BY SUM(mills) DESC, description) AS position
    FROM positive WHERE description IS NOT NULL AND description <> ''
    GROUP BY stock_code, description
), totals AS (
    SELECT stock_code, SUM(mills) AS revenue_mills, SUM(quantity) AS units_sold,
           COUNT(DISTINCT invoice_no) AS invoice_count
    FROM positive GROUP BY stock_code
), ranked AS (
    SELECT *, SUM(revenue_mills) OVER () AS total,
           SUM(revenue_mills) OVER (ORDER BY revenue_mills DESC, stock_code ROWS UNBOUNDED PRECEDING) AS running
    FROM totals
)
SELECT r.stock_code, n.description, revenue_mills, units_sold, invoice_count,
       100.0 * revenue_mills / total AS revenue_share_pct,
       100.0 * running / total AS cumulative_revenue_share_pct,
       CASE WHEN 100 * running <= 80 * total THEN 'A'
            WHEN 100 * running <= 95 * total THEN 'B' ELSE 'C' END AS abc_segment
FROM ranked r LEFT JOIN names n ON n.stock_code = r.stock_code AND n.position = 1;

CREATE VIEW vw_product_sales AS
SELECT stock_code, description, ROUND(revenue_mills / 1000.0, 2) AS positive_sales_revenue_gbp,
       units_sold, invoice_count
FROM vw_product_abc ORDER BY revenue_mills DESC, stock_code;

DROP VIEW IF EXISTS vw_signed_bridge;
CREATE VIEW vw_signed_bridge AS
SELECT transaction_type, COUNT(*) AS lines, COUNT(DISTINCT invoice_no) AS invoices,
       SUM(unit_price < 0) AS negative_price_lines, SUM(unit_price = 0) AS zero_price_lines,
       SUM(CAST(ROUND(unit_price * 1000) AS INTEGER) * quantity) / 1000.0 AS signed_value_gbp
FROM cleaned_transactions GROUP BY transaction_type;

DROP VIEW IF EXISTS vw_adjustments;
CREATE VIEW vw_adjustments AS
SELECT transaction_type,
       ROUND(SUM(line_value_gbp), 2) AS signed_value_gbp,
       COUNT(*) AS line_count,
       COUNT(DISTINCT invoice_no) AS invoice_count
FROM cleaned_transactions
WHERE transaction_type IN ('cancellation', 'return_or_adjustment')
GROUP BY transaction_type;

-- Reporting definitions. Eligibility is the versioned code-level classification
-- delivered by the pipeline. Aggregate source lines independently of the rankings.
DROP VIEW IF EXISTS vw_merchandise;
CREATE VIEW vw_merchandise AS
SELECT s.* FROM vw_positive_sales_lines s
JOIN product_eligibility e USING (stock_code) WHERE e.eligible = 1;

DROP VIEW IF EXISTS vw_completed_months;
CREATE VIEW vw_completed_months AS SELECT * FROM monthly_periods WHERE status = 'complete';

DROP VIEW IF EXISTS vw_customer_months;
CREATE VIEW vw_customer_months AS
WITH activity AS (
 SELECT DISTINCT customer_id, substr(invoice_date,1,7) AS period
 FROM vw_positive_sales_lines WHERE customer_id IS NOT NULL
), starts AS (
 SELECT *, MIN(period) OVER (PARTITION BY customer_id) AS cohort FROM activity
)
SELECT *, 12*(substr(period,1,4)-substr(cohort,1,4)) +
          substr(period,6,2)-substr(cohort,6,2) AS age FROM starts;

DROP VIEW IF EXISTS vw_coverage;
CREATE VIEW vw_coverage AS
SELECT COUNT(DISTINCT invoice_no) AS invoices,
 COUNT(DISTINCT CASE WHEN customer_id IS NOT NULL THEN invoice_no END) AS known_invoices,
 COUNT(DISTINCT customer_id) AS customers, COUNT(DISTINCT country) AS countries,
 SUM(quantity) AS units, SUM(line_value_gbp) AS positive_gbp,
 SUM(CASE WHEN customer_id IS NULL THEN line_value_gbp ELSE 0 END) AS missing_gbp
FROM vw_positive_sales_lines;

DROP VIEW IF EXISTS vw_weighted_retention;
CREATE VIEW vw_weighted_retention AS
SELECT months_since_first_purchase, SUM(customers) AS retained, SUM(cohort_size) AS eligible,
       100.0*SUM(customers)/NULLIF(SUM(cohort_size),0) AS retention_pct
FROM cohort_observations WHERE status='complete' GROUP BY months_since_first_purchase;

DROP VIEW IF EXISTS vw_retail_metrics;
CREATE VIEW vw_retail_metrics AS
WITH totals AS (
 SELECT SUM(signed_value_gbp) AS signed_gbp,
 SUM(CASE WHEN transaction_type='cancellation' THEN signed_value_gbp END) AS cancellation_gbp,
 SUM(CASE WHEN transaction_type='other' THEN signed_value_gbp END) AS other_gbp,
 SUM(CASE WHEN transaction_type='return_or_adjustment' THEN signed_value_gbp END) AS adjustment_gbp
 FROM vw_signed_bridge
), customer AS (
 SELECT AVG(monetary_gbp) AS average_customer_gbp, AVG(frequency) AS average_orders,
        AVG(frequency>1)*100 AS repeat_pct FROM customer_summary
)
SELECT *, positive_gbp / invoices AS average_invoice_gbp,
 ABS(cancellation_gbp)*100.0/positive_gbp AS cancellation_ratio_pct,
 (SELECT SUM(line_value_gbp) FROM vw_merchandise) AS merchandise_gbp
FROM vw_coverage CROSS JOIN totals CROSS JOIN customer;
