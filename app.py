
import streamlit as st
import pandas as pd
from pipeline import load_data, reconcile

st.set_page_config(
    page_title="SwiftShip | Loss & Reconciliation Dashboard",
    page_icon="🚚",
    layout="wide"
)

st.title("🚚 SwiftShip Logistics — Financial Loss Dashboard")
st.caption(
    "Assignment prototype • Synthetic demonstration data • "
    "All monetary calculations are performed in Python/SQLite"
)

con = load_data()
reconcile(con)

exceptions = pd.read_sql_query(
    "SELECT * FROM exceptions ORDER BY amount_at_risk DESC", con
)
orders = pd.read_sql_query("SELECT * FROM orders", con)
quarantine = pd.read_sql_query(
    "SELECT * FROM quarantine ORDER BY id DESC", con
)

if exceptions.empty:
    st.info("No exceptions found.")
    st.stop()

total = float(exceptions.amount_at_risk.sum())
sla_count = int(
    (exceptions.exception_type == "SLA breach").sum()
)
orders_count = max(len(orders), 1)

overcharges = float(
    exceptions.loc[
        exceptions.exception_type == "Billing overcharge",
        "amount_at_risk"
    ].sum()
)

a, b, c, d = st.columns(4)

a.metric("Total quantified $ at risk", f"${total:,.2f}")
b.metric(
    "SLA breach rate",
    f"{sla_count / orders_count:.1%}",
    help="SLA breach exceptions divided by loaded ERP orders."
)
c.metric("Billing overcharges found", f"${overcharges:,.2f}")
d.metric("Quarantined records", len(quarantine))

st.info(
    "The dashboard uses a documented demo rule: SLA penalty = "
    "10% of order value for Enterprise and 5% for Standard. "
    "Billing tolerance = 2%. Stalled shipments have $0 priced "
    "impact until a contractual fee/credit is supplied. "
    "Unsupported non-USD invoices are quarantined rather than "
    "converted using an invented exchange rate."
)

st.subheader("Explore exceptions")

x, y, z = st.columns(3)

carriers = ["All"] + sorted(
    exceptions.carrier.dropna().unique().tolist()
)
tiers = ["All"] + sorted(
    exceptions.tier.dropna().unique().tolist()
)
types = ["All"] + sorted(
    exceptions.exception_type.dropna().unique().tolist()
)

fc = x.selectbox("Carrier", carriers)
ft = y.selectbox("Customer tier", tiers)
fe = z.selectbox("Exception type", types)

f = exceptions.copy()

if fc != "All":
    f = f[f.carrier == fc]

if ft != "All":
    f = f[f.tier == ft]

if fe != "All":
    f = f[f.exception_type == fe]

st.dataframe(
    f[
        [
            "exception_id",
            "order_id",
            "exception_type",
            "carrier",
            "tier",
            "amount_at_risk",
            "details"
        ]
    ],
    use_container_width=True,
    hide_index=True
)

st.subheader("Order, tracking and invoice records side by side")

available_ids = f.exception_id.tolist()

if available_ids:
    selected = st.selectbox("Choose an exception", available_ids)
else:
    st.warning("No exceptions match the selected filters.")
    st.stop()

row = exceptions[exceptions.exception_id == selected].iloc[0]
oid = row.order_id

l, r, q = st.columns(3)

with l:
    st.markdown("**ERP order**")
    o = orders[orders.order_id == oid]
    st.dataframe(o, hide_index=True, use_container_width=True)

with r:
    st.markdown("**Carrier tracking**")
    ev = pd.read_sql_query(
        """
        SELECT event_id, status, event_time_utc, carrier
        FROM events
        WHERE order_id = ?
        ORDER BY event_time_utc
        """,
        con,
        params=(oid,)
    )
    st.dataframe(ev, hide_index=True, use_container_width=True)

with q:
    st.markdown("**Invoice ledger**")
    inv = pd.read_sql_query(
        """
        SELECT invoice_id, amount_usd, currency,
               invoice_status, carrier
        FROM invoices
        WHERE order_id = ?
        """,
        con,
        params=(oid,)
    )
    st.dataframe(inv, hide_index=True, use_container_width=True)

st.subheader("Quarantine queue")

st.write(
    "These records were not loaded because they could not be "
    "safely interpreted. The exact reason and original record "
    "are retained."
)

st.dataframe(
    quarantine[["source", "record_key", "reason", "raw_record"]],
    use_container_width=True,
    hide_index=True
)

st.download_button(
    "Download exceptions CSV",
    f.to_csv(index=False).encode(),
    file_name="swiftship_exceptions.csv",
    mime="text/csv"
)
