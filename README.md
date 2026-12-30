# SwiftShip Logistics — Forward Deployed Engineer Assignment

A Python + SQLite + Streamlit prototype that connects ERP orders, carrier tracking webhooks and billing records; quarantines unreadable data; detects four exception types; calculates financial exposure in code; and displays the findings in a public dashboard.

> **Important:** The included records are synthetic assignment data. SLA penalty rates and billing tolerance are explicitly labelled demo assumptions, not real SwiftShip contract terms.

## 1. Run locally (Windows)

1. Install Python 3.10 or newer from https://www.python.org/downloads/ and select **Add Python to PATH** during setup.
2. Download/clone this repository and open the folder in Command Prompt or VS Code.
3. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```
4. Install packages:

   ```bash
   pip install -r requirements.txt
   ```
5. Generate the sample input files (already included in `data/`, but safe to regenerate):

   ```bash
   python generate_data.py
   ```
6. Run the data pipeline and see counts:

   ```bash
   python pipeline.py
   ```
7. Open the dashboard:

   ```bash
   streamlit run app.py
   ```

## 2. Project files

- `data/erp_orders.csv` — ERP order export.
- `data/tracking_events.json` — carrier webhook events.
- `data/invoices.json` — billing ledger.
- `generate_data.py` — deterministic dirty sample-data generator.
- `pipeline.py` — parsing, quarantine, idempotent loading, reconciliation and financial calculations.
- `app.py` — Streamlit dashboard.
- `build_outputs.py` — generates evidence-backed diagnosis and customer documents.
- `output/` — generated handover, diagnosis and email drafts.
- `swiftship.db` — local SQLite database, generated on first run (do not commit this file).

## 3. Reconciliation rules

- **SLA breach:** delivered after promised timestamp, or not delivered after promised timestamp. Demo penalty = 10% of order value for Enterprise and 5% for Standard.
- **Billing overcharge:** invoice above contracted rate by more than 2%; also flags invoices against cancelled orders and duplicate invoices.
- **Stalled shipment:** latest status is not Delivered and no update for more than 48 hours. Direct dollar impact is set to $0 because the brief provides no contractual fee/credit for a stall.
- **Orphan or conflict:** tracking or billing record with no matching ERP order. Orphan invoice amount is quantified; orphan tracking has no direct billed amount.
- **Quarantine:** invalid date/amount and unsupported currency records retain raw data and exact reason. Unsupported INR is not converted because no approved exchange rate was supplied.

## 4. Idempotency

Tables use primary keys and `INSERT OR IGNORE`; rerunning the same batch does not create duplicate orders, webhook events or invoices. Quarantine also has a uniqueness constraint on source, record key and reason. Reconciliation rebuilds the exception table from the current loaded data.

## 5. Deploy publicly

1. Create a public GitHub repository and upload the project files. Do not upload `.venv/` or `swiftship.db`.
2. Open https://share.streamlit.io/ and sign in with GitHub.
3. Choose **New app**, select your repository, branch `main`, and main file `app.py`.
4. Deploy. Open the generated public URL in an incognito/private browser to confirm it works without login.

## 6. Before using with real company data

Replace the demo penalty rates and tolerance with signed contract terms; add approved FX conversion; confirm carrier status mappings; connect production data securely; add authentication and audit controls; and validate results with Operations and Finance.
