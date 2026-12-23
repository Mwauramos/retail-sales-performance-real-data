# Dataset source and attribution

This project uses the **Online Retail** dataset by Daqing Chen, published by the UCI Machine Learning Repository.

- Dataset page: <https://archive.ics.uci.edu/dataset/352/online+retail>
- DOI: <https://doi.org/10.24432/C5BW33>
- Official downloadable archive used by the reproducible script: <https://archive.ics.uci.edu/static/public/352/online+retail.zip>
- Licence: Creative Commons Attribution 4.0 International (CC BY 4.0)
- Citation: Chen, D. (2015). *Online Retail* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5BW33.

The script downloads the archive into the local `data/raw/` directory, extracts the supplied Excel workbook, and records the workbook SHA-256 in `reports/data_quality_audit.json`. Raw data and detailed transaction-level outputs are excluded from Git to keep the repository focused and reproducible. The original downloaded workbook is not modified.

UCI describes the data as transactions from a UK-based, registered non-store online retailer between 1 December 2010 and 9 December 2011. Invoice numbers beginning with `C` indicate cancellation records. The source owner, not this project, defines the dataset's original collection and fields.

The published tables and charts are derived material. The project normalizes fields, removes exact duplicates, classifies transactions and produces summary tables. The original workbook is preserved locally. The data licence is [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) and applies to the source dataset.
