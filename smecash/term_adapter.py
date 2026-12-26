"""New limited IDR term adapter. Calls original schedule functions; no lender policy."""
from . import exact, term_core

def project(draft):
    if set(draft)!={'country','budget','equity','rate','months'} or draft['country']!='ID' or draft['equity']!='0':
        raise ValueError('Only the synthetic unsecured IDR order is supported')
    p=int(draft['budget'])*100;rate=draft['rate'];n=int(draft['months'])
    q=term_core.quote(p,'IDR',rate,n)
    if q.status!='QUOTABLE':return {'ok':False}
    rows,years=term_core._schedule(p,q,rate)
    return {'ok':True,'months':rows,'total_interest':exact.money(q.total-p),'scheduled_total':exact.money(q.total),'final_balance':rows[-1]['closing'],'peak_payment':exact.money(term_core.peak(q.total,n))}
