"""Original order decision function ranges. Synthetic unsecured IDR scenario only."""
from calendar import monthrange
from datetime import date
from . import exact, term_adapter as term
from .check import check
M=exact.money
C=exact.cash_cents
CHOICES={"make":"Kerjakan sendiri","partner":"Pakai mitra"}
class _UnsupportedCollateral:
    def property_review(self,*args,**kwargs):
        raise NotImplementedError("Collateral evaluation not included in this edition")
guide=_UnsupportedCollateral()

def attests(key,value):
    return value=='basis' or (key=='cash_proof' and value=='limited')


def end_month(day,i):
    y,m=divmod(day.month-1+i,12)
    return date(day.year+y,m+1,monthrange(day.year+y,m+1)[1]).isoformat()


def cash_right(f,opened):
    """One opening balance. Unlocking part of it is never an inflow."""
    proof=f.get('cash_proof')
    amount=int(f['cash'])*100 if 'cash' in f else None
    limit=day=None
    if amount is not None and proof=='basis':
        limit,day=amount,opened
    elif amount is not None and proof=='limited' and 'cash_limit' in f:
        limit=int(f['cash_limit'])*100
        day=f.get('cash_on')
    def available(at):
        if limit is None or not at or (limit and not day):
            return None
        return M(limit if day and day<=at else 0)
    return dict(reported=M(amount) if amount is not None else None,
                authority=proof or 'unknown',limit=M(limit) if limit is not None else None,
                effective=day,at_open=available(opened),at_spend=available(f.get('spend')))


def compute(f):
    """All cash events in integer hundredths. No intra-period netting."""
    def val(k):return int(f[k])*100 if k in f else None
    revenue=val('revenue');advance=val('advance');balance=val('cash')
    loan=val('loan')
    required=['revenue','stock','extras','partner','cash','units','spend','paid','advance','terms',
              'open','net','order_proof','cash_proof','loan']
    if f.get('cash_proof')=='limited' or 'cash_limit' in f or 'cash_on' in f:
        required+=['cash_limit']
        if f.get('cash_limit')!='0':required+=['cash_on']
    if advance:required+=['advance_on']
    if loan:required+=['draw','rate','tenor','fee','use','condition']
    secured=loan and f.get('condition')=='secured'
    if secured:required+=['right','reference','prior','valued','known']
    missing=[k for k in required if k not in f]
    issues=[]
    for k in ('cash_proof','order_proof'):
        if not attests(k,f.get(k)): issues.append(k)
    opened=f.get('open','')+'-01' if f.get('open') else None
    if opened and any(v<opened for v in [f[k] for k in ('spend','paid','advance_on') if k in f]):
        issues.append('history')
    if f.get('spend') and f.get('paid') and f['spend']>f['paid']:issues.append('sequence')
    if advance and 'advance_on' in f and 'paid' in f and f['advance_on']>f['paid']:issues.append('advance_sequence')
    if opened and 'paid' in f and f['paid']>end_month(date.fromisoformat(opened),359):issues.append('horizon')
    schedule=None
    if loan and all(k in f for k in ('draw','tenor','rate','fee')):
        schedule=term.project(dict(country='ID',budget=f['loan'],equity='0',rate=f['rate'],months=f['tenor']))
        check(schedule and schedule['ok'],'loan','Pokok terlalu kecil untuk jadwal ini.')
    prop=None
    if secured and 'draw' in f:
        prop=guide.property_review(dict(country='ID',asset='warehouse',valuation='appraisal',
            title='reported' if f.get('right')=='pledge' else 'unknown',as_of=f['draw'],
            **{('value_known' if k=='known' else k):f[k] for k in ('reference','prior','valued','known') if k in f}),loan)
    blockage=[]
    if loan:
        if opened and 'draw' in f and f['draw']<opened: blockage.append('draw_history')
        if opened and schedule and end_month(date.fromisoformat(f['draw']),int(f['tenor'])-1)>end_month(date.fromisoformat(opened),359):
            blockage.append('draw_history')
        if 'draw' in f and 'spend' in f and f['draw']>f['spend']:blockage.append('late_draw')
        if secured:
            if f.get('right')!='pledge':blockage.append('right')
            if not prop or prop['status']!='ILLUSTRATIVE' or 'prior' not in f:blockage.append('appraisal')
        if not schedule or 'condition' not in f or 'use' not in f:blockage.append('terms')
    liquidity=cash_right(f,opened)
    out=dict(currency='IDR',liquidity=liquidity,missing=missing,issues=issues,property=prop,loan_holds=blockage,
             credit_approval_issued=False,human_review='PENDING',paths={},decision='ASK',selection=None)
    core=all(k in f for k in required if k not in ('loan','draw','tenor','rate','fee','use','condition','right','reference','prior','valued','known','partner','terms','stock','extras'))
    # An unresolved right may support a nominal comparison, never a
    # spendable balance. Zero has to be established explicitly.
    core=core and liquidity['at_open'] is not None
    best=[]
    for key in CHOICES:
        cost=val('partner') if key=='partner' else (val('stock')+val('extras') if 'stock' in f and 'extras' in f else None)
        margin=revenue-cost if revenue is not None and cost is not None else None
        due=f.get('terms') if key=='partner' else 'upfront'
        need=max(0,cost-balance) if cost is not None and balance is not None and due=='upfront' else None
        path=dict(cost=M(cost) if cost is not None else None,margin=M(margin) if margin is not None else None,
                  initial_gap=M(need) if need is not None else None)
        out['paths'][key]=path
        if not (core and due and margin is not None) or any(i in issues for i in ('history','sequence','advance_sequence','horizon')):continue
        for mode in ('cash','finance'):
            use=mode=='finance'
            if use and (not loan or not schedule or 'draw_history' in blockage or 'late_draw' in blockage):continue
            holds=list(issues)
            events=[]
            def event(day,order,what,amount):
                events.append((day,order,what,amount))
            horizon=f['paid']
            fees=0
            if use:
                holds.extend(blockage)
                if f.get('use') not in ('order','stock' if key=='make' else 'vendor'):holds.append('purpose')
                if due=='settled' or loan>(val('stock') if f.get('use')=='stock' and key=='make' else cost):
                    holds.append('allocation')
                event(f['draw'],1,'loan',loan)
                event(f['draw'],2,'fee',-val('fee'))
                fees=val('fee')+C(schedule['total_interest'])
                for i,r in enumerate(schedule['months']):
                    day=end_month(date.fromisoformat(f['draw']),i)
                    event(day,8,'debit',-C(r['payment']))
                    horizon=max(day,horizon)
            if advance:event(f['advance_on'],3,'advance',advance)
            event(f['spend'] if due=='upfront' else f['paid'],4 if due=='upfront' else 7,'cost',-cost)
            event(f['paid'],6,'buyer',revenue-advance)
            for i in range(360):
                day=end_month(date.fromisoformat(opened),i)
                if day>horizon:break
                event(day,5,'regular',val('net'))
            cap=C(liquidity['limit'])
            start=C(liquidity['at_open'])
            unlock=liquidity['effective']
            if cap and opened<unlock<=horizon:
                event(unlock,0,'unlock',0)
            ledger=[]
            # Earmarked principal is unavailable until qualifying spend.
            # Keep book balance and free balance distinct even before the fee.
            def stream(items):
                total=balance
                reserved=0
                restricted=balance-start
                for day,_,kind,amt in sorted(items):
                    if kind=='unlock':restricted=balance-cap
                    total+=amt
                    if kind=='loan':reserved=amt
                    if kind=='cost':reserved=0
                    yield day,kind,amt,total,reserved,restricted,total-reserved-restricted
            running=low=start
            tight=opened
            first_gap=None
            for day,kind,amt,total,reserved,restricted,running in stream(events):
                if running<low:low,tight=running,day
                if running<0 and not first_gap:first_gap=day
                if kind=='cost':at_cost=running
                ledger.append(dict(day=day,kind=kind,amount=M(amt),book=M(total),reserved=M(reserved),
                                   restricted=M(restricted),balance=M(running)))
            conditional=margin-fees
            state='HOLD' if holds else 'GAP' if low<0 else 'LOSS' if conditional<=0 else 'READY'
            path[mode]=dict(net=M(conditional),charge=M(fees),minimum=M(low),date=tight,
                            gap=M(max(0,-low)),end=M(running),events=ledger,holds=holds,state=state,
                            first_gap=first_gap,at_cost=M(at_cost),illustration_only=bool(holds))
            # Bringing permission forward moves no money. Verify the proposed
            # earlier release covers every event, including fees and later debt.
            # The ledger keeps cents. Offers must be enterable in whole IDR.
            remedy=((-low+99)//100)*100 if low<0 else 0
            if state=='GAP' and first_gap and cap and first_gap<unlock:
                # A replacement mandate has ONE amount and date. Remove the
                # old release even on later dates, then price the whole path.
                without_limit=[C(e['balance'])-(cap if e['day']>=unlock else 0)
                               for e in ledger if e['day']>=first_gap]
                required_limit=-min(without_limit)
                request=((required_limit+99)//100)*100
                if request<=cap and min(without_limit)+request>=0:
                    path[mode]['earlier_access']=dict(amount=M(request),by=first_gap,original=unlock)
            # A customer advance is a transfer in time, never new revenue.
            # Test the entire path again. Never offer to fix an earlier fee
            # shortfall or a post-settlement shortfall with a deposit.
            if state=='GAP' and not advance and remedy<revenue:
                retimed=[(d,i,k,a-(remedy if k=='buyer' else 0)) for d,i,k,a in events]
                shifted=list(stream(retimed+[(f['spend'],3,'advance',remedy)]))
                if min(e[-1] for e in shifted)>=0 and shifted[-1][-1]==running:
                    path[mode]['advance_needed']=M(remedy)
            if state=='READY':best.append((conditional,not use,low,key,mode))
    if best and not any(k in missing for k in ('terms','partner','stock','extras')):
        score,_,_,key,mode=max(best)
        out.update(decision='PLAN',selection=dict(path=key,mode=mode,net=M(score)))
    elif core and all('cash' in a for a in out['paths'].values()) and not issues:
        out['decision']='DEFER' if not missing else 'ASK'
    return out

