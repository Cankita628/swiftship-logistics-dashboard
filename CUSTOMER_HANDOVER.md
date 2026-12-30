# SwiftShip Logistics — Customer Handover

**Prepared for:** VP of Operations  
**Purpose:** Initial reconciliation of ERP, carrier tracking and billing data

## Executive diagnosis

The prototype loaded 60 unique ERP orders, 169 unique tracking events and 62 unique invoices.

It identified **$11,687.96 in quantified exposure** under the demonstration rules below. 2 records were quarantined for review rather than silently discarded.

This is a quantified exposure in the generated sample, not a verified monthly loss or guaranteed recovery.

### Exposure by exception type

- **SLA breach:** $8,650.11
- **Billing overcharge:** $3,037.85
- **Stalled shipment:** $0.00
- **Orphan or conflict:** $0.00

### Exposure by carrier

- **DTDC:** $4,728.74
- **Delhivery:** $4,095.40
- **BlueDart:** $2,863.82

### Three highest-value fixes

1. **SLA breach:** $8,650.11 quantified exposure in this sample.
2. **Billing overcharge:** $3,037.85 quantified exposure in this sample.


Stalled shipments and zero-value conflicts may still require operational attention even when they do not have a quantified financial impact.

The sample does not establish a complete month of transaction coverage. Therefore, the quantified exposure above must not be presented as a verified monthly savings forecast. SwiftShip should measure a complete 30-day production period before confirming monthly savings.

### Three highest-value individual cases

1. **Billing overcharge — SS0017:** $771.18. Cancelled ERP order has invoice(s): INV0017, INV_CANCEL_17. Full billed amount flagged for review.
2. **Billing overcharge — SS0044:** $715.16. Cancelled ERP order has invoice(s): INV0044. Full billed amount flagged for review.
3. **SLA breach — SS0024:** $498.80. Promised 2026-12-24T05:03:40+00:00; delivered at 2026-12-28T01:03:40+00:00; penalty rule 10% of order value.

## Calculation rules and limitations

- SLA penalty is modelled as 10% of order value for Enterprise and 5% for Standard. SwiftShip must replace these demonstration rates with signed contract terms before using the figures for claims.
- Billing tolerance is 2% above the contracted rate. For non-cancelled orders, overcharge exposure is the total invoice amount minus the contracted rate plus the 2% tolerance. For cancelled orders with invoices, the full billed amount is flagged for review.
- Multiple invoices for one order are aggregated before comparison with the contracted rate. They are not automatically assumed to be duplicate charges.
- Stalled shipment means no tracking update for more than 48 hours while the latest known status is PickedUp, InTransit, Delayed or OutForDelivery. It is counted operationally but assigned $0 direct exposure because no financial penalty rate was supplied.
- Non-USD invoices are quarantined because no approved exchange rate was supplied. No currency conversion has been guessed.
- Tracking or billing records without a matching ERP order are identified as orphan records.
- The dataset is synthetic and generated for this assignment; figures are not actual SwiftShip financial results.

## Day 1 and next 30 days

**Day 1:** Operations reviews the dashboard, prioritises the highest-value exceptions, validates contract rates, contacts carriers using the dispute template, and reviews the quarantine queue. The pipeline can be rerun safely: primary keys prevent duplicate imports.

**Weeks 2–4:** SwiftShip IT should provide read-only ERP access, the approved carrier status mapping and webhook retry policy, signed carrier rate cards, currency conversion policy, and invoice/cancellation references. Integrate scheduled feeds, agree ownership for each exception, and test against a month of production records before enabling automated disputes.

## Operations runbook

**If a carrier feed goes down:** Record the outage start and affected carrier; notify the carrier integration contact; do not mark shipments Delivered without evidence; use the last known status and flag records older than 48 hours; when service returns, replay events using event IDs so duplicates are ignored; reconcile the backlog and document the outage.

**If quarantined records pile up:** Check the source and exact quarantine reason; group by carrier/feed and error type; correct the upstream format or mapping with IT; preserve the original raw record; replay only after validation; verify that the record appears once and that exception totals update. Never delete quarantine entries to make the queue look clean.

## 30-day success measures

- At least 98% of incoming records processed without quarantine, after excluding agreed unsupported formats.
- 100% of duplicate event IDs safely ignored on replay.
- 100% of invoice exceptions linked to an ERP order or explicitly quarantined as orphaned.
- Reduce median time to identify a stalled shipment to under 1 business day after the 48-hour threshold.
- Track disputed dollars, carrier credits received and confirmed SLA penalties separately. Agree recovery targets after validating the real contracts and baseline.

**Immediate decision requested:** Approve access to ERP and carrier contract data, and nominate one Operations owner and one IT owner for the 30-day integration plan.
