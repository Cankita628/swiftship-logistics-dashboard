# Top 3 exceptions — evidence-backed diagnosis

All values below are generated from the SQLite database.
## 1. Billing overcharge — SS0017
- Carrier: Delhivery | Tier: Standard | Amount at risk: $771.18
- ERP promised delivery: 2026-12-26T01:01:00+00:00
- Tracking evidence: PickedUp at 2026-12-28T07:01:25+00:00 (event EV0017_1); InTransit at 2026-12-29T01:01:25+00:00 (event EV0017_2); Delivered at 2026-12-30T19:01:25+00:00 (event EV0017_3)
- Invoice evidence: INV0017 billed $346.18; INV_CANCEL_17 billed $425.00
- Finding: Cancelled ERP order has issued invoice(s): INV0017, INV_CANCEL_17.

## 2. Billing overcharge — SS0044
- Carrier: Delhivery | Tier: Standard | Amount at risk: $715.16
- ERP promised delivery: 2026-12-26T04:01:25+00:00
- Tracking evidence: PickedUp at 2026-12-27T07:01:25+00:00 (event EV0044_1); InTransit at 2026-12-28T01:01:25+00:00 (event EV0044_2); Delivered at 2026-12-29T19:01:25+00:00 (event EV0044_3)
- Invoice evidence: INV0044 billed $715.16
- Finding: Cancelled ERP order has issued invoice(s): INV0044.

## 3. SLA breach — SS0024
- Carrier: DTDC | Tier: Enterprise | Amount at risk: $498.80
- ERP promised delivery: 2026-12-23T23:01:25+00:00
- Tracking evidence: PickedUp at 2026-12-25T07:01:25+00:00 (event EV0024_1); InTransit at 2026-12-26T01:01:25+00:00 (event EV0024_2); Delivered at 2026-12-27T19:01:25+00:00 (event EV0024_3)
- Invoice evidence: INV0024 billed $259.99
- Finding: Promised 2026-12-23T23:01:25+00:00; latest status Delivered at 2026-12-27T19:01:25+00:00; penalty rule 10% of order value.
