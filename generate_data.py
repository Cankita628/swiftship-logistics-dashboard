import json, csv, random
from datetime import datetime, timedelta, timezone
from pathlib import Path

random.seed(42)
BASE = Path(__file__).parent / 'data'
BASE.mkdir(exist_ok=True)
now = datetime.now(timezone.utc).replace(microsecond=0)
carriers = ['BlueDart', 'Delhivery', 'DTDC']
orders=[]
for i in range(1,61):
    tier = 'Enterprise' if i % 3 == 0 else 'Standard'
    carrier = carriers[(i-1)%3]
    promised = now - timedelta(days=random.randint(1,8), hours=random.randint(1,20))
    value = round(random.uniform(500,5000),2)
    contracted = round(random.uniform(150,700),2)
    status = 'Cancelled' if i in (17,44) else 'Active'
    orders.append({'order_id':f'SS{i:04d}','customer_tier':tier,'carrier':carrier,'promised_delivery_utc':promised.isoformat(),'order_value_usd':value,'contracted_rate_usd':contracted,'status':status})
# mixed date formats and one malformed ERP row
for i,o in enumerate(orders):
    if i%4==0: o['promised_delivery_utc']=datetime.fromisoformat(o['promised_delivery_utc']).strftime('%d/%m/%Y %H:%M')
orders.append({'order_id':'','customer_tier':'Standard','carrier':'BlueDart','promised_delivery_utc':'not-a-date','order_value_usd':'bad','contracted_rate_usd':200,'status':'Active'})
# Duplicate ERP order row to test idempotent upsert
orders.append(dict(orders[4]))
with open(BASE/'erp_orders.csv','w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=orders[0].keys());w.writeheader();w.writerows(orders)

# Events: three per order, with some delayed / out-of-order / repeated and orphan events
events=[]
for i in range(1,61):
    oid=f'SS{i:04d}'; base=now-timedelta(days=random.randint(2,7))
    delivered = i%5 not in (0,)
    statuses=['PickedUp','InTransit'] + (['Delivered'] if delivered else [])
    for j,s in enumerate(statuses):
        ts=base+timedelta(hours=[0,18,60][j])
        if i%7==0 and s=='InTransit': ts=now-timedelta(hours=60) # stalled
        events.append({'event_id':f'EV{i:04d}_{j+1}','order_id':oid,'status':s,'event_time_utc':ts.isoformat(),'carrier':carriers[(i-1)%3]})
# duplicate same event ID, intentionally exact duplicate
if events:
    events.append(dict(events[8]))
# orphan event
events_orphan = None
events.append({'event_id':'EV_ORPHAN_1','order_id':'SS9999','status':'Delivered','event_time_utc':now.isoformat(),'carrier':'BlueDart'})
# Write JSON webhook feed
with open(BASE/'tracking_events.json','w',encoding='utf-8') as f: json.dump(events,f,indent=2)

invoices=[]
for i in range(1,61):
    o=next(x for x in orders if x.get('order_id')==f'SS{i:04d}')
    contracted=float(o['contracted_rate_usd'])
    amount=round(contracted*random.uniform(0.85,1.18),2)
    # ensure several overcharges
    if i%6==0: amount=round(contracted*1.15,2)
    invoices.append({'invoice_id':f'INV{i:04d}','order_id':f'SS{i:04d}','carrier':carriers[(i-1)%3],'amount_usd':amount,'currency':'USD','invoice_status':'Issued'})
# duplicate invoice, cancelled shipment invoice, mixed currency format, orphan invoice
dup=dict(invoices[2]); dup['invoice_id']='INV_DUP_0003'; invoices.append(dup)
invoices.append({'invoice_id':'INV_CANCEL_17','order_id':'SS0017','carrier':'BlueDart','amount_usd':'$425.00','currency':'USD','invoice_status':'Issued'})
invoices.append({'invoice_id':'INV_ORPHAN_1','order_id':'SS9998','carrier':'DTDC','amount_usd':'INR 2,500.00','currency':'INR','invoice_status':'Issued'})
with open(BASE/'invoices.json','w',encoding='utf-8') as f: json.dump(invoices,f,indent=2)
print(f'Generated {len(orders)} ERP rows, {len(events)} tracking events, {len(invoices)} invoices in {BASE}')
