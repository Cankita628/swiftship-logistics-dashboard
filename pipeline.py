import csv
import json
import sqlite3
import re

from pathlib import Path
from datetime import datetime, timezone


ROOT = Path(__file__).parent
DATA = ROOT / "data"
DB = ROOT / "swiftship.db"

TOLERANCE = 0.02


# --------------------------------------------------
# 1. DATABASE CONNECTION AND TABLE CREATION
# --------------------------------------------------

def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row

    con.executescript("""
    CREATE TABLE IF NOT EXISTS orders(
        order_id TEXT PRIMARY KEY,
        customer_tier TEXT,
        carrier TEXT,
        promised_delivery_utc TEXT,
        order_value_usd REAL,
        contracted_rate_usd REAL,
        status TEXT
    );

    CREATE TABLE IF NOT EXISTS events(
        event_id TEXT PRIMARY KEY,
        order_id TEXT,
        status TEXT,
        event_time_utc TEXT,
        carrier TEXT
    );

    CREATE TABLE IF NOT EXISTS invoices(
        invoice_id TEXT PRIMARY KEY,
        order_id TEXT,
        carrier TEXT,
        amount_usd REAL,
        currency TEXT,
        invoice_status TEXT
    );

    CREATE TABLE IF NOT EXISTS quarantine(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT,
        record_key TEXT,
        raw_record TEXT,
        reason TEXT,
        quarantined_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS exceptions(
        exception_id TEXT PRIMARY KEY,
        order_id TEXT,
        exception_type TEXT,
        carrier TEXT,
        tier TEXT,
        amount_at_risk REAL,
        details TEXT
    );

    CREATE UNIQUE INDEX IF NOT EXISTS uq_quarantine_record
    ON quarantine(source, record_key, reason);
    """)

    return con


# --------------------------------------------------
# 2. DATE CONVERSION
# --------------------------------------------------

def parse_date(value):

    if not value:
        raise ValueError("Missing promised/event timestamp")

    try:
        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed.astimezone(timezone.utc).isoformat()

    except Exception:
        pass

    formats = (
        "%d/%m/%Y %H:%M",
        "%d-%m-%Y %H:%M",
        "%Y-%m-%d %H:%M:%S"
    )

    for fmt in formats:
        try:
            parsed = datetime.strptime(value, fmt)
            parsed = parsed.replace(tzinfo=timezone.utc)

            return parsed.isoformat()

        except Exception:
            continue

    raise ValueError(f"Unrecognized date format: {value}")


# --------------------------------------------------
# 3. MONEY CONVERSION
# --------------------------------------------------

def money(value, currency="USD"):

    currency = str(currency).upper()

    if currency != "USD":
        raise ValueError(
            f"Unsupported currency: {currency}; "
            "USD conversion rate not configured"
        )

    cleaned = re.sub(r"[$, ]", "", str(value))

    try:
        return round(float(cleaned), 2)

    except Exception:
        raise ValueError(f"Invalid USD amount: {value}")


# --------------------------------------------------
# 4. QUARANTINE INVALID RECORDS
# --------------------------------------------------

def quarantine(con, source, key, row, reason):

    con.execute(
        """
        INSERT OR IGNORE INTO quarantine
        (source, record_key, raw_record, reason)
        VALUES (?, ?, ?, ?)
        """,
        (
            source,
            str(key),
            json.dumps(row),
            reason
        )
    )


# --------------------------------------------------
# 5. LOAD DATA FROM CSV AND JSON FILES
# --------------------------------------------------

def load_data():

    con = connect()

    # Load ERP orders
    with open(
        DATA / "erp_orders.csv",
        newline="",
        encoding="utf-8"
    ) as f:

        reader = csv.DictReader(f)

        for row in reader:

            key = row.get("order_id") or "UNKNOWN"

            try:

                if not row.get("order_id"):
                    raise ValueError("Missing order_id")

                promised = parse_date(
                    row.get("promised_delivery_utc")
                )

                value = money(
                    row.get("order_value_usd")
                )

                rate = money(
                    row.get("contracted_rate_usd")
                )

                con.execute(
                    """
                    INSERT OR IGNORE INTO orders
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row["order_id"],
                        row["customer_tier"],
                        row["carrier"],
                        promised,
                        value,
                        rate,
                        row["status"]
                    )
                )

            except Exception as e:

                quarantine(
                    con,
                    "ERP",
                    key,
                    row,
                    str(e)
                )

    # Load tracking events
    with open(
        DATA / "tracking_events.json",
        encoding="utf-8"
    ) as f:

        events = json.load(f)

    for row in events:

        try:

            if not row.get("event_id"):
                raise ValueError("Missing event_id")

            if not row.get("order_id"):
                raise ValueError("Missing order_id")

            timestamp = parse_date(
                row.get("event_time_utc")
            )

            valid_statuses = {
                "PickedUp",
                "InTransit",
                "Delayed",
                "OutForDelivery",
                "Delivered"
            }

            if row.get("status") not in valid_statuses:
                raise ValueError("Unknown tracking status")

            con.execute(
                """
                INSERT OR IGNORE INTO events
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    row["event_id"],
                    row["order_id"],
                    row["status"],
                    timestamp,
                    row["carrier"]
                )
            )

        except Exception as e:

            quarantine(
                con,
                "TRACKING",
                row.get("event_id", "UNKNOWN"),
                row,
                str(e)
            )

    # Load invoices
    with open(
        DATA / "invoices.json",
        encoding="utf-8"
    ) as f:

        invoices = json.load(f)

    for row in invoices:

        try:

            if not row.get("invoice_id"):
                raise ValueError("Missing invoice_id")

            if not row.get("order_id"):
                raise ValueError("Missing order_id")

            amount = money(
                row.get("amount_usd"),
                row.get("currency", "USD")
            )

            con.execute(
                """
                INSERT OR IGNORE INTO invoices
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    row["invoice_id"],
                    row["order_id"],
                    row["carrier"],
                    amount,
                    row.get("currency", "USD"),
                    row.get("invoice_status", "Issued")
                )
            )

        except Exception as e:

            quarantine(
                con,
                "BILLING",
                row.get("invoice_id", "UNKNOWN"),
                row,
                str(e)
            )

    con.commit()

    return con


# --------------------------------------------------
# 6. RECONCILIATION AND EXCEPTION DETECTION
# --------------------------------------------------

def reconcile(con):

    # Clear previous exception results before recalculating.
    con.execute("DELETE FROM exceptions")

    # Read ERP orders
    orders = {
        row["order_id"]: dict(row)
        for row in con.execute("SELECT * FROM orders")
    }

    # Group tracking events by order
    events_by = {}

    for event in con.execute(
        "SELECT * FROM events ORDER BY event_time_utc"
    ):

        events_by.setdefault(
            event["order_id"], []
        ).append(dict(event))

    # Group invoices by order
    invoices_by = {}

    for invoice in con.execute("SELECT * FROM invoices"):

        invoices_by.setdefault(
            invoice["order_id"], []
        ).append(dict(invoice))

    now = datetime.now(timezone.utc)

    out = []

    # Helper function to create exception records
    def add(
        oid,
        typ,
        carrier,
        tier,
        amount,
        details,
        source_key=None
    ):

        exception_id = f"{oid}|{typ}"

        if source_key:
            exception_id += f"|{source_key}"

        out.append((
            exception_id,
            oid,
            typ,
            carrier,
            tier,
            round(float(amount), 2),
            details
        ))

    # --------------------------------------------------
    # A. CHECK ERP-LINKED ORDERS
    # --------------------------------------------------

    for oid, order in orders.items():

        ev = events_by.get(oid, [])
        invs = invoices_by.get(oid, [])

        promised = datetime.fromisoformat(
            order["promised_delivery_utc"]
        )

        # ----------------------------------------------
        # SLA BREACH DETECTION
        # ----------------------------------------------

        delivered = [
            event for event in ev
            if event["status"] == "Delivered"
        ]

        # Do not count cancelled orders as overdue shipments.
        if order["status"].lower() != "cancelled":

            if delivered:

                delivery_time = max(
                    datetime.fromisoformat(
                        event["event_time_utc"]
                    )
                    for event in delivered
                )

                if delivery_time > promised:

                    rate = (
                        0.10
                        if order["customer_tier"] == "Enterprise"
                        else 0.05
                    )

                    impact = round(
                        order["order_value_usd"] * rate,
                        2
                    )

                    add(
                        oid,
                        "SLA breach",
                        order["carrier"],
                        order["customer_tier"],
                        impact,
                        (
                            f"Promised {order['promised_delivery_utc']}; "
                            f"delivered at {delivery_time.isoformat()}; "
                            f"penalty rule {rate:.0%} of order value."
                        )
                    )

            # No Delivered event and promised date has passed
            elif now > promised:

                rate = (
                    0.10
                    if order["customer_tier"] == "Enterprise"
                    else 0.05
                )

                impact = round(
                    order["order_value_usd"] * rate,
                    2
                )

                add(
                    oid,
                    "SLA breach",
                    order["carrier"],
                    order["customer_tier"],
                    impact,
                    (
                        f"Promised {order['promised_delivery_utc']}; "
                        f"no Delivered tracking event found; "
                        f"penalty rule {rate:.0%} of order value."
                    )
                )

        # ----------------------------------------------
        # STALLED SHIPMENT DETECTION
        # ----------------------------------------------

        if ev:

            latest = max(
                ev,
                key=lambda x: x["event_time_utc"]
            )

            latest_dt = datetime.fromisoformat(
                latest["event_time_utc"]
            )

            active_statuses = {
                "PickedUp",
                "InTransit",
                "Delayed",
                "OutForDelivery"
            }

            hours_since_update = (
                now - latest_dt
            ).total_seconds() / 3600

            if (
                latest["status"] in active_statuses
                and hours_since_update > 48
            ):

                add(
                    oid,
                    "Stalled shipment",
                    order["carrier"],
                    order["customer_tier"],
                    0,
                    (
                        f"Latest update {latest['status']} at "
                        f"{latest['event_time_utc']}; "
                        f"no update for more than 48 hours. "
                        "Direct dollar impact not priced in source contract."
                    )
                )

        # ----------------------------------------------
        # CONTRADICTORY TRACKING STATUS DETECTION
        # ----------------------------------------------

        delivered_times = [
            datetime.fromisoformat(event["event_time_utc"])
            for event in ev
            if event["status"] == "Delivered"
        ]

        if delivered_times:

            last_delivered = max(delivered_times)

            later_events = [
                event for event in ev
                if (
                    datetime.fromisoformat(
                        event["event_time_utc"]
                    ) > last_delivered
                    and event["status"] != "Delivered"
                )
            ]

            if later_events:

                conflict = max(
                    later_events,
                    key=lambda x: x["event_time_utc"]
                )

                add(
                    oid,
                    "Orphan or conflict",
                    order["carrier"],
                    order["customer_tier"],
                    0,
                    (
                        "Shipment was marked Delivered, but a later "
                        f"tracking event shows {conflict['status']} "
                        f"at {conflict['event_time_utc']}."
                    ),
                    source_key="STATUS"
                )

        # ----------------------------------------------
        # BILLING OVERCHARGE DETECTION
        # ----------------------------------------------

        # Cancelled order with invoice:
        # Flag the complete billed amount.
        if (
            order["status"].lower() == "cancelled"
            and invs
        ):

            amount = sum(
                invoice["amount_usd"]
                for invoice in invs
            )

            invoice_ids = ", ".join(
                invoice["invoice_id"]
                for invoice in invs
            )

            add(
                oid,
                "Billing overcharge",
                order["carrier"],
                order["customer_tier"],
                amount,
                (
                    f"Cancelled ERP order has invoice(s): "
                    f"{invoice_ids}. "
                    "Full billed amount flagged for review."
                )
            )

        # For other orders, compare total invoice amount
        # against the contracted rate plus 2% tolerance.
        elif invs:

            total_billed = sum(
                invoice["amount_usd"]
                for invoice in invs
            )

            limit = (
                order["contracted_rate_usd"]
                * (1 + TOLERANCE)
            )

            if total_billed > limit:

                exposure = total_billed - limit

                invoice_ids = ", ".join(
                    invoice["invoice_id"]
                    for invoice in invs
                )

                add(
                    oid,
                    "Billing overcharge",
                    order["carrier"],
                    order["customer_tier"],
                    exposure,
                    (
                        f"Invoice(s) {invoice_ids} total "
                        f"${total_billed:.2f}; "
                        f"contracted rate "
                        f"${order['contracted_rate_usd']:.2f}; "
                        f"2% tolerance limit ${limit:.2f}; "
                        f"amount above tolerance ${exposure:.2f}."
                    )
                )

    # --------------------------------------------------
    # B. ORPHAN TRACKING RECORDS
    # --------------------------------------------------

    for oid, ev in events_by.items():

        if oid not in orders:

            add(
                oid,
                "Orphan or conflict",
                ev[0]["carrier"],
                "Unknown",
                0,
                (
                    f"Tracking records exist for {oid}, "
                    "but no ERP order matches."
                ),
                source_key="TRACKING"
            )

    # --------------------------------------------------
    # C. ORPHAN BILLING RECORDS
    # --------------------------------------------------

    for oid, invs in invoices_by.items():

        if oid not in orders:

            amount = sum(
                invoice["amount_usd"]
                for invoice in invs
            )

            invoice_ids = ", ".join(
                invoice["invoice_id"]
                for invoice in invs
            )

            add(
                oid,
                "Orphan or conflict",
                invs[0]["carrier"],
                "Unknown",
                amount,
                (
                    f"Invoice(s) {invoice_ids} "
                    f"have no matching ERP order."
                ),
                source_key="BILLING"
            )

    # --------------------------------------------------
    # D. SAVE EXCEPTIONS TO DATABASE
    # --------------------------------------------------

    con.executemany(
        """
        INSERT OR REPLACE INTO exceptions
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        out
    )

    con.commit()

    return out


# --------------------------------------------------
# 7. MAIN PROGRAM
# --------------------------------------------------

if __name__ == "__main__":

    con = load_data()

    rows = reconcile(con)

    print("\n========== SWIFTSHIP PIPELINE RESULTS ==========\n")

    print(
        "Loaded orders:",
        con.execute(
            "SELECT COUNT(*) FROM orders"
        ).fetchone()[0]
    )

    print(
        "Loaded events:",
        con.execute(
            "SELECT COUNT(*) FROM events"
        ).fetchone()[0]
    )

    print(
        "Loaded invoices:",
        con.execute(
            "SELECT COUNT(*) FROM invoices"
        ).fetchone()[0]
    )

    print(
        "Quarantined:",
        con.execute(
            "SELECT COUNT(*) FROM quarantine"
        ).fetchone()[0]
    )

    print("Exceptions:", len(rows))

    total_risk = sum(
        row[5] for row in rows
    )

    print(
        "Total quantified $ at risk:",
        round(total_risk, 2)
    )

    print("\n===============================================\n")

    con.close()
