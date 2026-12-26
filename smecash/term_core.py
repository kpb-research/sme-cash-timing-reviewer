"""Original exact schedule function ranges, used by a bounded reviewer adapter."""
from fractions import Fraction
from . import exact

def quote(cents, currency, rate, months):
    if currency == 'IDR':
        if cents % 100:
            raise exact.InputError('principal', 'Expected whole rupiah.')
        return exact.price(cents // 100, rate, months)
    if currency != 'USD':
        raise exact.InputError('currency', 'Unsupported illustration.')
    # Scenario rates are unit fractions. Applicant rates are percentage points.
    return exact.price(exact.money(cents), rate + 'e-2', months, scenario=True)


def _row(ident, opening, payment, principal):
    return dict(ident, opening=exact.money(opening), payment=exact.money(payment),
                principal=exact.money(principal), interest=exact.money(payment-principal),
                closing=exact.money(opening-principal))


def peak(total,months):
    """Largest debit in a cumulative half-up stream, expressed in minor units."""
    return (total+months-1)//months


def _schedule(p, q, rate):
    n = q.months
    r = Fraction(rate) / 1200
    b = r.denominator
    a = b + r.numerator
    # Cumulative principal equals P ((1+r)^k - 1)/((1+r)^n - 1).
    # Use one integer recurrence, even for tiny non-zero monthly rates.
    start = power = b ** n
    divisor = a ** n - start
    total = q.total
    months, years = [], []
    retired = paid = 0
    for k in range(1, n+1):
        if k % 12 == 1:
            year_start, year_paid, year_retired = k, paid, retired
        if divisor:
            power = (power // b) * a
            target = exact.minor(p * (power-start), 100 * divisor)
        else:
            target = exact.minor(p*k, 100*n)
        cumulative = exact.minor(k * q.numerator, q.denominator)
        payment = cumulative - paid
        left = p - retired
        # In the final months, the remaining balance must never exceed all
        # remaining payments combined. This matters even at one cent.
        part = min(left, payment, max(0, target-retired, left-(total-cumulative)))
        months.append(_row(dict(month=k), left, payment, part))
        paid, retired = cumulative, retired+part
        if k % 12 == 0 or k == n:
            years.append(_row(dict(year=len(years)+1, first_month=year_start, last_month=k),
                              p-year_retired, paid-year_paid, retired-year_retired))
    if paid != total or retired != p:
        raise ArithmeticError('Schedule cannot reconcile to the exact quote.')
    return months, years

