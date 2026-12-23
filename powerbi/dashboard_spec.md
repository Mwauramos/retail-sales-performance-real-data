# Power BI report and refresh

The six-page report covers Executive Overview, Sales Patterns, Product Performance, Geographic Performance, Customer Analytics, and Cancellations & Adjustments. The dark sidebar is a native page navigator. In Desktop edit mode use Ctrl+click. The report uses 1280 × 720 canvases and native visuals.

The report imports 15 summary CSVs. It keeps monthly, weekday, hourly, country, product, customer, cohort and reconciliation summaries at their source grains. There is no shared detail fact table. Unsupported cross-summary interactions are suppressed or return blank. The monthly chart filters monthly KPI cards, while the market mix and all-data trading cards stay fixed. ABC contribution clears just the segment denominator filter. Geography excludes the UK from the international Top 10 by explicit category. Cohort percentages use ratios over eligible completed periods, with no summed percentage totals.

## Refresh on another computer

1. Run the pipeline from the repository root and confirm that the analytical tests pass.
2. Back up the PBIX. Open it in Power BI Desktop and choose Transform data. Check each import's Source step for the previous absolute path.
3. Point each Source step to the matching generated CSV on your computer. Preserve UTF-8, text keys, numeric data types and blank retention values. Keep the existing table names and transformations.
4. Apply changes, refresh, and rerun the 21 baseline checks against the current model. Recheck monthly selection, ABC classes, market filters, cohort totals and signed value.
5. Save only the intended report copy.

See the [metric definitions](../docs/metric_definitions.md), [CSV contracts](../docs/phase2_outputs.md), and [release checklist](../docs/release.md). The original 71 validated measures remain in the model. Additional display measures are presentation helpers. The model imports a customer-level table and local file paths. Review those before distributing the PBIX.
