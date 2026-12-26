"""New public reviewer adapter using original order ledger and exact schedule ranges."""
from copy import deepcopy
from datetime import date
from http.server import HTTPServer, BaseHTTPRequestHandler
import argparse,json
from smecash.order import compute

FIXED={'units':'500','revenue':'18000000','stock':'6000000','extras':'1000000','partner':'9000000','spend':'2026-09-05','terms':'upfront','cash':'2000000','net':'0','advance':'0','paid':'2026-09-29','order_proof':'basis','cash_proof':'basis','open':'2026-09','loan':'7000000','draw':'2026-09-01','rate':'0','tenor':'2','fee':'100000','use':'order','condition':'plain'}

def review(paid,authority='basis'):
    if type(paid)!=str or date.fromisoformat(paid).isoformat()!=paid or not '2026-09-05'<=paid<='2026-10-31':raise ValueError('Date outside this synthetic exercise')
    if authority not in ('basis','blocked'):raise ValueError('Unknown authority option')
    f=deepcopy(FIXED);f['paid']=paid;f['cash_proof']=authority
    result=compute(f)
    path=result['paths']['make'].get('finance')
    return {'cash_date':paid,'authority':authority,'decision':result['decision'],'selection':result['selection'],'liquidity':result['liquidity'],'issues':result['issues'],'finance':path,'same_day_assumption':'Customer receipt precedes debit on the same day; actual clearing order is not verified.','credit_approval_issued':result['credit_approval_issued'],'scope':'SYNTHETIC_APPLICANT_PREPARATION_ONLY'}

def compare(paid='2026-10-01',authority='basis'):
    return {'before':review('2026-09-29'),'after':review(paid,authority)}

PAGE='''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Order cash timing</title><style>*{box-sizing:border-box}body{margin:auto;max-width:850px;padding:22px;font:16px system-ui;background:#f2f7f4;color:#1c3029}section{background:white;border:1px solid #c5d6cd;border-radius:12px;padding:16px}input,select,button{font:inherit;max-width:100%;padding:8px}button{background:#145c46;color:white;border:0;border-radius:7px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px;margin:14px 0}dl{display:grid;grid-template-columns:1fr auto;gap:7px}dd{margin:0;font-weight:700}details{font-size:13px;overflow-wrap:anywhere}.hold{color:#9c4022}.fit{color:#12665b}small{color:#40574f}</style><h1>Closing cash does not establish payment-time liquidity</h1><p>Fictional order example. IDR 18m receipt; IDR 7m production cost; IDR 7m illustrative unsecured loan with two month-end debits. Opening available cash IDR 2m.</p><section><label for="paid">Correct customer clearing date</label><p><input id="paid" type="date" min="2026-09-05" max="2026-10-31" value="2026-10-01"></p><label for="rights">Opening cash rights</label><p><select id="rights"><option value="basis">Reported free opening cash</option><option value="blocked">Rights unverified</option></select> <button id="apply">Compare</button></p><small>Same-day receipts are assumed before debits; verify actual clearing order. No lender approval, financing recommendation or real business data.</small></section><div id="results" class="grid" aria-live="polite"></div><p id="error" role="alert"></p><small>New stateless reviewer adapter calls the original order cash calculation and schedule ranges. It does not reproduce the complete original application or durable revision store.</small><script>const r=document.getElementById('results'),e=document.getElementById('error');function fmt(x){return x==null?'UNKNOWN':'Rp '+new Intl.NumberFormat('en-US',{maximumFractionDigits:2}).format(Number(x))}function render(data){r.replaceChildren();for(let [key,name] of [['before','Before correction'],['after','After correction']]){const a=data[key],b=a.finance||{},s=document.createElement('section'),h=document.createElement('h2');h.textContent=name;s.append(h);const verdict=document.createElement('strong');verdict.textContent=a.decision==='PLAN'?'CONDITIONAL PLAN':a.decision==='DEFER'?'DEFER — funding gap':'ASK — evidence incomplete';verdict.className=a.decision==='PLAN'?'fit':'hold';s.append(verdict);const dl=document.createElement('dl');for(let [k,v] of [['Customer clearing date',a.cash_date],['First shortfall',b.first_gap||'—'],['Funding gap',fmt(b.gap)],['Minimum free cash',fmt(b.minimum)],['Closing free cash',fmt(b.end)],['Reported opening balance',fmt(a.liquidity.reported)],['Opening cash authorized for use',fmt(a.liquidity.at_open)]]){let dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=k;dd.textContent=v;dl.append(dt,dd)}s.append(dl);if(b.events){let d=document.createElement('details'),summary=document.createElement('summary');summary.textContent='Dated ledger';d.append(summary);for(let x of b.events){let row=document.createElement('p');row.textContent=x.day+' · '+x.kind+' · '+fmt(x.balance);d.append(row)}s.append(d)}r.append(s)}}async function go(){e.textContent='';try{const res=await fetch('/review',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({paid:document.getElementById('paid').value,authority:document.getElementById('rights').value})});if(!res.ok)throw Error('Choose a valid date and evidence status.');render(await res.json())}catch(x){e.textContent=x.message}}document.getElementById('apply').addEventListener('click',go);go()</script>'''
class Handler(BaseHTTPRequestHandler):
    def send_payload(self,status,typ,data):
        self.send_response(status);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.path=='/':self.send_payload(200,'text/html; charset=utf-8',PAGE.encode())
        else:self.send_payload(404,'text/plain',b'Not found')
    def do_POST(self):
        if self.path!='/review':self.send_payload(404,'text/plain',b'Not found');return
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=1024:raise ValueError('request size')
            def pairs(xs):
                d=dict(xs)
                if len(d)!=len(xs):raise ValueError('duplicate key')
                return d
            a=json.loads(self.rfile.read(n),object_pairs_hook=pairs)
            if not isinstance(a,dict) or set(a)!={'paid','authority'}:raise ValueError('request shape')
            self.send_payload(200,'application/json',json.dumps(compare(a['paid'],a['authority']),sort_keys=True).encode())
        except (ValueError,TypeError):self.send_payload(400,'application/json',b'{"error":"INVALID_REVIEW_INPUT"}')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--serve',action='store_true');p.add_argument('--paid',default='2026-10-01');p.add_argument('--authority',choices=['basis','blocked'],default='basis');p.add_argument('--port',type=int,default=8767);a=p.parse_args()
    if a.serve:HTTPServer(('127.0.0.1',a.port),Handler).serve_forever()
    else:print(json.dumps(compare(a.paid,a.authority),indent=2,sort_keys=True))
