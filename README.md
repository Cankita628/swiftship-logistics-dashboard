# SwiftShip Logistics — Reconciliation Dashboard

**An automated logistics reconciliation system for identifying SLA breaches, billing overcharges, stalled shipments and orphan records.**

## Live Application

**[Open SwiftShip Logistics Dashboard](https://swiftship-logistics.streamlit.app/)**

## GitHub Repository

https://github.com/Cankita628/swiftship-logistics-dashboard

## Project Overview

SwiftShip Logistics integrates data from three different sources:

- ERP order records
- Carrier tracking events
- Billing and invoice records

The system processes these datasets, identifies inconsistencies and financial exceptions, and provides an interactive dashboard for operational monitoring.

## Key Features

- Automated data ingestion and reconciliation.
- Duplicate record prevention and safe reruns.
- Invalid record quarantine with exact reasons.
- SLA breach detection.
- Billing overcharge detection with 2% tolerance.
- Stalled shipment identification.
- Orphan and contradictory tracking record detection.
- Financial exposure calculation by exception type and carrier.
- Interactive dashboard with filters and record-level investigation.

## Technology Stack

- Python
- SQLite
- Pandas
- Streamlit
- JSON and CSV

## Project Structure

```text
swiftship-logistics-dashboard/
│
├── app.py
├── pipeline.py
├── build_outputs.py
├── generate_data.py
├── requirements.txt
├── README.md
│
├── data/
│   ├── erp_orders.csv
│   ├── tracking_events.json
│   └── invoices.json
│
└── output/
    ├── TOP_3_DIAGNOSIS.md
    ├── CUSTOMER_EMAILS.md
    └── CUSTOMER_HANDOVER.md
```

## How to Run Locally

Install the required dependencies:

```bash
pip install -r requirements.txt
```

Generate sample data:

```bash
python generate_data.py
```

Run the reconciliation pipeline:

```bash
python pipeline.py
```

Generate reports:

```bash
python build_outputs.py
```

Launch the dashboard:

```bash
streamlit run app.py
```

## Sample Results

The latest generated dataset produced:

- **Total quantified exposure:** $11,687.96
- **ERP orders loaded:** 60
- **Tracking events loaded:** 169
- **Invoices loaded:** 62
- **Records quarantined:** 2

These are demonstration results from synthetic assignment data, not actual SwiftShip financial results.

## Documentation

Detailed reports are available in the `output/` folder:

- Top 3 exception diagnosis
- Customer communication emails
- Customer handover document for VP of Operations

## Note

This project was developed as a logistics reconciliation prototype. Financial penalty rates and billing rules are demonstration assumptions and should be validated against actual carrier contracts before production use.
