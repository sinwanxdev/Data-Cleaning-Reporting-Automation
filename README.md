# Data Cleaning & Reporting Automation

Automated Python pipeline for cleaning messy order CSV data, recording every transformation in an audit log, and generating Excel, HTML, CSV, and PNG chart reports.

## Features

- **Text & null normalisation:** Trims whitespace across all columns and converts common null tokens (`""`, `n/a`, `na`, `null`, `none`, `nan`, `-`, `?`) to missing values.
- **Deduplication:** Removes exact duplicate rows and repeated `order_id` entries (keeping the first occurrence).
- **Date standardisation:** Parses 6 date formats (`%Y-%m-%d`, `%d/%m/%Y`, `%d-%b-%Y`, `%d.%m.%Y`, `%d-%m-%Y`, `%m-%d-%Y`, day-first preferred) into `YYYY-MM-DD`; drops rows with unparseable or missing dates.
- **Name & categorical standardisation:**
  - Title-cases `customer_name` and fills missing values with `Unknown`.
  - Maps city aliases (`Madras` → `Chennai`, `Bangalore` → `Bengaluru`, `New Delhi` → `Delhi`, `Hyd` → `Hyderabad`) and title-cases; fills missing values with `Unknown`.
  - Maps category variants (`Electronic`, `Clothes`, `Apparel`, `Grocery`, `Furnitures`, `Sport`) to canonical names (`Electronics`, `Clothing`, `Groceries`, `Furniture`, `Sports`); fills missing values with `Unknown`.
  - Title-cases `status` and replaces values outside `{Delivered, Shipped, Cancelled, Returned, Pending}` with `Unknown`.
- **Contact validation:**
  - Validates `email` with regex, lowercases valid values, blanks invalid ones, and adds an `email_valid` boolean column.
  - Strips non-digit characters from `phone`, keeps the last 10 digits, and blanks invalid numbers.
- **Numeric cleaning & imputation:**
  - Strips non-numeric characters from `unit_price`, replaces outliers (`> 5×` category median or `<= 0`) with missing values, and imputes missing prices with the category median (falling back to overall median).
  - Converts negative `quantity` values to absolute values and imputes missing quantities with the overall median (as integers).
  - Computes `total_amount` (`quantity * unit_price`) and `month` (`YYYY-MM`).
- **Audit trail:** Logs each step, issue description, count of affected records, and action taken in `cleaning_log.csv`.
- **Automated reporting:**
  - `cleaned_orders.csv`: Cleaned dataset sorted by `order_date`.
  - `sales_report.xlsx`: Formatted 7-sheet Excel workbook (`Summary` with embedded charts, `Cleaning Log`, `Quality Profile`, `Monthly`, `By Category`, `By City`, `Cleaned Data`).
  - `sales_report.html`: Self-contained single-page HTML report with KPIs, base64-embedded charts, and the cleaning audit table.
  - `chart_monthly.png`, `chart_category.png`, `chart_city.png`, `chart_status.png`: Matplotlib visual summaries (net revenue excludes `Cancelled` and `Returned` orders).
- **Synthetic dataset generator:** Includes `generate_messy_data.py` to regenerate a deliberately messy 3,120-row sample dataset at `input/raw_orders.csv`.

## Tech Stack

- **Language:** Python 3
- **Core libraries (used in code):** `pandas`, `numpy`, `matplotlib`, `openpyxl`
- **Additional entries in `requirements.txt`:** `scikit-learn`, `seaborn` (listed but not imported by the current scripts)
- **Launchers:** Windows batch (`run_automation.bat`) and POSIX shell (`run_automation.sh`)

## Prerequisites

- Python 3
- `pip`

## Installation

```bash
git clone https://github.com/sinwanxdev/Data-Cleaning-Reporting-Automation.git
cd Data-Cleaning-Reporting-Automation
pip install -r requirements.txt
```

## Configuration

The cleaning rules are defined as module-level constants in [clean_and_report.py](clean_and_report.py):

- `NULL_TOKENS`: Strings treated as missing values.
- `CITY_MAP`: Alias-to-canonical city mapping.
- `CAT_MAP`: Variant-to-canonical category mapping.
- `DATE_FORMATS`: Ordered list of accepted date formats (first match wins; day-first is preferred over month-first).
- `EMAIL_RE`: Regular expression for email validation.
- `VALID_STATUS`: Allowed order statuses.

CLI arguments:

- `--input`: Path to input CSV file (default: `input/raw_orders.csv`).
- `--outdir`: Output directory for generated reports and charts (default: `output`).

## Usage

### Run the pipeline

```bash
python clean_and_report.py --input input/raw_orders.csv --outdir output
```

Or use the helper scripts:

- **Windows:** Double-click `run_automation.bat` or run `run_automation.bat` from Command Prompt.
- **Linux / macOS:**
  ```bash
  chmod +x run_automation.sh
  ./run_automation.sh
  ```

### Regenerate sample messy input data (optional)

```bash
python generate_messy_data.py
```

This overwrites `input/raw_orders.csv` with a synthetic 3,120-row dataset (seeded with `numpy.random.default_rng(5)`).

### Scheduling (optional)

- **Linux / macOS (`cron`):**
  ```cron
  0 7 * * * cd /path/to/Data-Cleaning-Reporting-Automation && python3 clean_and_report.py
  ```
- **Windows:** Point Task Scheduler to `run_automation.bat`.

## Sample Output

Using the included synthetic dataset (`input/raw_orders.csv`):

| Metric | Value |
|---|---|
| Raw rows | 3,120 |
| Clean rows | 2,970 |
| Net revenue (excl. Cancelled/Returned) | ₹27.86M |
| Net orders | 2,395 |
| Avg order value | ₹11,632 |
| Top category | Electronics |
| Top city | Chennai |
| Cancel/Return rate | 19.4% |
| Missing cells (before → after) | 615 → 219 |

The remaining 219 missing cells are invalid or missing emails intentionally left blank rather than fabricated.

### Sample Charts

| Monthly Net Revenue | Net Revenue by Category |
|---|---|
| ![Monthly net revenue](output/chart_monthly.png) | ![Net revenue by category](output/chart_category.png) |

| Top Cities by Net Revenue | Order Status Mix |
|---|---|
| ![Top cities by net revenue](output/chart_city.png) | ![Order status mix](output/chart_status.png) |

### Generated Files (`output/`)

| File | Description |
|---|---|
| `cleaned_orders.csv` | Analysis-ready cleaned dataset sorted by `order_date` |
| `cleaning_log.csv` | Audit trail of every cleaning step and record count |
| `sales_report.xlsx` | 7-sheet formatted Excel workbook with embedded charts |
| `sales_report.html` | Self-contained HTML report with KPIs, charts, and cleaning log |
| `chart_monthly.png` | Monthly net revenue line chart |
| `chart_category.png` | Net revenue by category horizontal bar chart |
| `chart_city.png` | Top 8 cities by net revenue horizontal bar chart |
| `chart_status.png` | Order status distribution donut chart |

## Project Structure

```text
.
├── .gitignore
├── LICENSE
├── README.md
├── clean_and_report.py      # Main cleaning, profiling, charting, and reporting CLI
├── generate_messy_data.py   # Synthetic messy orders CSV generator
├── requirements.txt         # Python package dependencies
├── run_automation.bat       # Windows launcher
├── run_automation.sh        # Linux/macOS launcher
├── input/
│   └── raw_orders.csv       # Synthetic messy input dataset (3,120 rows)
└── output/
    ├── chart_category.png
    ├── chart_city.png
    ├── chart_monthly.png
    ├── chart_status.png
    ├── cleaned_orders.csv
    ├── cleaning_log.csv
    ├── sales_report.html
    └── sales_report.xlsx
```

## Testing & Verification

There is currently no automated test suite in this repository. To verify changes manually, run the pipeline on the included sample dataset and inspect `output/cleaning_log.csv`, `output/cleaned_orders.csv`, `output/sales_report.xlsx`, and `output/sales_report.html`.

## Known Limitations

- **Currency prefix parsing (`Rs.`):** In `clean_and_report.py`, `unit_price` strips non-digit/non-dot characters (`[^\d.]`), so values formatted like `Rs. 905` keep the leading period and parse as `0.905` instead of `905`.
- **Phone normalisation:** Non-digit stripping keeps the last 10 digits without validating country codes or digit counts beyond length 10.
- **Ambiguous dates:** Dates like `03-04-2025` are interpreted as day-first (`%d-%m-%Y`) because `%d-%m-%Y` appears before `%m-%d-%Y` in `DATE_FORMATS`.
- **Unused dependencies:** `requirements.txt` lists `scikit-learn` and `seaborn`, which are not imported by the current scripts.
- **Hardcoded schema:** The pipeline expects the column schema produced by `generate_messy_data.py` (`order_id`, `order_date`, `customer_name`, `email`, `phone`, `city`, `category`, `quantity`, `unit_price`, `status`).

## Contributing

Issues and pull requests are welcome. Please open an issue to discuss significant changes before submitting a pull request.

## License

This project is licensed under the [MIT License](LICENSE).
