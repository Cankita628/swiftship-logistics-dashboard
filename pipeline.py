import csv, json, sqlite3, re
from pathlib import Path
from datetime import datetime, timezone

ROOT=Path(__file__).parent; DATA=ROOT/'data'; DB=ROOT/'swiftship.db'
TOLERANCE=0.02

def connect():
    con=sqlite3.connect(DB); con.row_factory=sqlite3.Row
    con.executescript('''
    CREATE TABLE IF NOT EXISTS orders(order_id TEXT PRIMARY KEY, customer_tier TEXT, carrier TEXT, promised_delivery_utc TEXT, order_value_usd REAL, contracted_rate_usd REAL, status TEXT);
    CREATE TABLE IF NOT EXISTS events(event_id TEXT PRIMARY KEY, order_id TEXT, status TEXT, event_time_utc TEXT, carrier TEXT);
    CREATE TABLE IF NOT EXISTS invoices(invoice_id TEXT PRIMARY KEY, order_id TEXT, carrier TEXT, amount_usd REAL, currency TEXT, invoice_status TEXT);
    CREATE TABLE IF NOT EXISTS quarantine(id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, record_key TEXT, raw_record TEXT, reason TEXT, quarantined_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS exceptions(exception_id TEXT PRIMARY KEY, order_id TEXT, exception_type TEXT, carrier TEXT, tier TEXT, amount_at_risk REAL, details TEXT);
    CREATE UNIQUE INDEX IF NOT EXISTS uq_quarantine_record ON quarantine(source,record_key,reason);
    '''); return con

def parse_date(value):
    if not value: raise ValueError('Missing promised/event timestamp')
    try: return datetime.fromisoformat(value.replace('Z','+00:00')).astimezone(timezone.utc).isoformat()
    except Exception: pass
    for fmt in ('%d/%m/%Y %H:%M','%d-%m-%Y %H:%M','%Y-%m-%d %H:%M:%S'):
        try: return datetime.strptime(value,fmt).replace(tzinfo=timezone.utc).isoformat()
        except Exception: continue
    raise ValueError(f'Unrecognized date format: {value}')

def money(value, currency='USD'):
    if currency != 'USD': raise ValueError(f'Unsupported currency: {currency}; USD conversion rate not configured')
    cleaned=re.sub(r'[$, ]','',str(value))
    try: return round(float(cleaned),2)
    except Exception: raise ValueError(f'Invalid USD amount: {value}')

def quarantine(con,source,key,row,reason):
    con.execute('INSERT OR IGNORE INTO quarantine(source,record_key,raw_record,reason) VALUES(?,?,?,?)',(source,str(key),json.dumps(row),reason))

def load_data():
    con=connect()
    with open(DATA/'erp_orders.csv',newline='',encoding='utf-8') as f:
        for row in csv.DictReader(f):
            key=row.get('order_id') or 'UNKNOWN'
            try:
                if not row.get('order_id'): raise ValueError('Missing order_id')
                promised=parse_date(row['promised_delivery_utc'])
                value=money(row['order_value_usd']); rate=money(row['contracted_rate_usd'])
                con.execute('INSERT OR IGNORE INTO orders VALUES(?,?,?,?,?,?,?)',(row['order_id'],row['customer_tier'],row['carrier'],promised,value,rate,row['status']))
            except Exception as e: quarantine(con,'ERP',key,row,str(e))
    events=json.load(open(DATA/'tracking_events.json',encoding='utf-8'))
    for row in events:
        try:
            if not row.get('event_id'): raise ValueError('Missing event_id')
            ts=parse_date(row.get('event_time_utc'))
            if row.get('status') not in {'PickedUp','InTransit','Delayed','OutForDelivery','Delivered'}: raise ValueError('Unknown tracking status')
            con.execute('INSERT OR IGNORE INTO events VALUES(?,?,?,?,?)',(row['event_id'],row['order_id'],row['status'],ts,row['carrier']))
        except Exception as e: quarantine(con,'TRACKING',row.get('event_id','UNKNOWN'),row,str(e))
    invoices=json.load(open(DATA/'invoices.json',encoding='utf-8'))
    for row in invoices:
        try:
            if not row.get('invoice_id'): raise ValueError('Missing invoice_id')
            amount=money(row.get('amount_usd'),row.get('currency','USD'))
            con.execute('INSERT OR IGNORE INTO invoices VALUES(?,?,?,?,?,?)',(row['invoice_id'],row['order_id'],row['carrier'],amount,row.get('currency','USD'),row.get('invoice_status','Issued')))
        except Exception as e: quarantine(con,'BILLING',row.get('invoice_id','UNKNOWN'),row,str(e))
    con.commit(); return con

def reconcile(con):
    con.execute('DELETE FROM exceptions')
    orders={r['order_id']:dict(r) for r in con.execute('SELECT * FROM orders')}
    events_by={}; invoices_by={}
    for e in con.execute('SELECT * FROM events ORDER BY event_time_utc'):
        events_by.setdefault(e['order_id'],[]).append(dict(e))
    for inv in con.execute('SELECT * FROM invoices'):
        invoices_by.setdefault(inv['order_id'],[]).append(dict(inv))
    now=datetime.now(timezone.utc); out=[]
    def add(oid,typ,carrier,tier,amount,details):
        eid=f'{oid}|{typ}'; out.append((eid,oid,typ,carrier,tier,round(float(amount),2),details))
    # ERP-linked exceptions
    for oid,o in orders.items():
        ev=events_by.get(oid,[]); invs=invoices_by.get(oid,[])
        if ev:
            latest=max(ev,key=lambda x:x['event_time_utc']); latest_dt=datetime.fromisoformat(latest['event_time_utc'])
            delivered=[x for x in ev if x['status']=='Delivered']
            promised=datetime.fromisoformat(o['promised_delivery_utc'])
            if (delivered and max(datetime.fromisoformat(x['event_time_utc']) for x in delivered)>promised) or (not delivered and now>promised):
                rate=0.10 if o['customer_tier']=='Enterprise' else 0.05
                impact=round(o['order_value_usd']*rate,2)
                add(oid,'SLA breach',o['carrier'],o['customer_tier'],impact,f"Promised {o['promised_delivery_utc']}; latest status {latest['status']} at {latest['event_time_utc']}; penalty rule {rate:.0%} of order value.")
            if latest['status'] in {'PickedUp','InTransit','Delayed','OutForDelivery'} and (now-latest_dt).total_seconds()>48*3600:
                add(oid,'Stalled shipment',o['carrier'],o['customer_tier'],0,f"Latest update {latest['status']} at {latest['event_time_utc']}; no update for more than 48 hours. Direct dollar impact not priced in source contract.")
        if o['status']=='Cancelled' and invs:
            amount=sum(x['amount_usd'] for x in invs)
            add(oid,'Billing overcharge',o['carrier'],o['customer_tier'],amount,f"Cancelled ERP order has issued invoice(s): {', '.join(x['invoice_id'] for x in invs)}.")
        elif len(invs)>1:
            # One invoice is legitimate; subsequent invoice amounts are duplicate exposure.
            amount=sum(x['amount_usd'] for x in sorted(invs,key=lambda x:x['invoice_id'])[1:])
            add(oid,'Billing overcharge',o['carrier'],o['customer_tier'],amount,f"Multiple invoices for one order: {', '.join(x['invoice_id'] for x in invs)}; duplicate amount counted after first invoice.")
        else:
            for x in invs:
                limit=o['contracted_rate_usd']*(1+TOLERANCE)
                if x['amount_usd']>limit:
                    add(oid,'Billing overcharge',o['carrier'],o['customer_tier'],x['amount_usd']-o['contracted_rate_usd'],f"Invoice {x['invoice_id']} is ${x['amount_usd']:.2f}; contracted rate ${o['contracted_rate_usd']:.2f}; 2% tolerance limit ${limit:.2f}.")
    # Orphan tracking and billing
    for oid,ev in events_by.items():
        if oid not in orders: add(oid,'Orphan or conflict',ev[0]['carrier'],'Unknown',0,f"Tracking records exist for {oid}, but no ERP order matches.")
    for oid,invs in invoices_by.items():
        if oid not in orders: add(oid,'Orphan or conflict',invs[0]['carrier'],'Unknown',sum(x['amount_usd'] for x in invs),f"Invoice(s) {', '.join(x['invoice_id'] for x in invs)} have no matching ERP order.")
    con.executemany('INSERT OR REPLACE INTO exceptions VALUES(?,?,?,?,?,?,?)',out); con.commit()
    return out

if __name__=='__main__':
    con=load_data(); rows=reconcile(con)
    print('Loaded orders:',con.execute('select count(*) from orders').fetchone()[0])
    print('Loaded events:',con.execute('select count(*) from events').fetchone()[0])
    print('Loaded invoices:',con.execute('select count(*) from invoices').fetchone()[0])
    print('Quarantined:',con.execute('select count(*) from quarantine').fetchone()[0])
    print('Exceptions:',len(rows))
    print('Total quantified $ at risk:',round(sum(r[5] for r in rows),2))
