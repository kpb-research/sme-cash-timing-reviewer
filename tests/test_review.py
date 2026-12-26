import unittest
from copy import deepcopy
from examples.reviewer import FIXED,review,compare
from smecash.order import compute,cash_right
from smecash.term_adapter import project
from smecash import exact

class Review(unittest.TestCase):
    def test_date_correction(self):
        p=compare();b,a=p['before'],p['after'];self.assertEqual(b['decision'],'PLAN');self.assertEqual(a['decision'],'DEFER');self.assertEqual(b['finance']['gap'],'0.00');self.assertEqual(a['finance']['gap'],'1600000.00');self.assertEqual(a['finance']['first_gap'],'2026-09-30');self.assertEqual(b['finance']['end'],'12900000.00');self.assertEqual(a['finance']['end'],b['finance']['end'])
    def test_same_day_order_disclosed(self):
        a=review('2026-09-30');self.assertEqual(a['decision'],'PLAN');self.assertIn('precedes debit',a['same_day_assumption']);events=[x['kind'] for x in a['finance']['events'] if x['day']=='2026-09-30'];self.assertLess(events.index('buyer'),events.index('debit'))
    def test_unverified_rights_do_not_become_zero(self):
        a=review('2026-10-01','blocked');self.assertEqual(a['decision'],'ASK');self.assertEqual(a['liquidity']['reported'],'2000000.00');self.assertIsNone(a['liquidity']['at_open']);self.assertIsNone(a['finance'])
    def test_fresh_date(self):self.assertEqual(review('2026-09-25')['decision'],'PLAN')
    def test_baseline_immutable(self):
        x=deepcopy(FIXED);compare();self.assertEqual(FIXED,x)
    def test_no_credit_approval(self):
        for d in ['2026-09-29','2026-10-01']:self.assertFalse(review(d)['credit_approval_issued'])
    def test_rights_delayed_not_new_cash(self):
        f={**FIXED,'cash_proof':'limited','cash_limit':'1000000','cash_on':'2026-09-04'};r=cash_right(f,'2026-09-01');self.assertEqual(r['reported'],'2000000.00');self.assertEqual(r['at_open'],'0.00');self.assertEqual(r['at_spend'],'1000000.00')
    def test_loan_reserved_before_eligible_cost(self):
        rows=review('2026-09-29')['finance']['events'];loan=next(x for x in rows if x['kind']=='loan');self.assertEqual(loan['reserved'],'7000000.00');self.assertEqual(loan['balance'],'2000000.00');self.assertEqual(loan['book'],'9000000.00')
    def test_exact_schedule(self):
        s=project(dict(country='ID',budget='7000000',equity='0',rate='0',months='2'));self.assertEqual([x['payment'] for x in s['months']],['3500000.00']*2);self.assertEqual(s['final_balance'],'0.00');self.assertEqual(s['total_interest'],'0.00')
    def test_nonzero_interest_schedule(self):
        s=project(dict(country='ID',budget='7000000',equity='0',rate='5.4',months='3'));self.assertEqual(s['final_balance'],'0.00');self.assertEqual(sum(exact.cash_cents(x['payment']) for x in s['months']),exact.cash_cents(s['scheduled_total']))
    def test_invalid_date_or_rights_rejected(self):
        for d in ('2026-09-01','2026-09-31','2026-11-01',None):self.assertRaises((ValueError,TypeError),review,d)
        self.assertRaises(ValueError,review,'2026-09-29','fake')
    def test_unauthorized_use_held(self):
        f={**FIXED,'use':'other'};r=compute(f);v=r['paths']['make']['finance'];self.assertEqual(v['state'],'HOLD');self.assertIn('purpose',v['holds']);self.assertNotEqual(r['decision'],'PLAN')
if __name__=='__main__':unittest.main()
