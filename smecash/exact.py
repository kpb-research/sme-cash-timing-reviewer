"""Bounded E1 input and annuity arithmetic. No float or active Decimal context."""
from dataclasses import dataclass
from functools import lru_cache
from math import gcd
import re

METHOD = 'IDR_MONTHLY_ANNUITY_RATIONAL_HALF_UP/1'
SCENARIO = 'POC3-SCENARIO-0.2'
PROFILE = 'DECIMAL_ASCII_160_128/1'
MAX_CHARS, MAX_DIGITS, MAX_SCALE = 160, 128, 128
APPLICANT_CAP, SCENARIO_CAP = 10**13, 10**15
MAX_BITS = 160_000
PLAIN = re.compile(r'([0-9]+)(?:\.([0-9]+))?')
SCIENTIFIC = re.compile(PLAIN.pattern + r'(?:[eE]([+-]?[0-9]+))?')


class InputError(ValueError):
    """Field-local refusal, safe to expose without reflecting untrusted text."""
    def __init__(self, field, reason, status='INVALID'):
        self.field = field
        self.status = status
        super().__init__(f'{field} · {reason}')


@dataclass(frozen=True)
class Value:
    numerator: int
    denominator: int
    text: str


def parse(raw, field, maximum, *, scenario=False, positive=False):
    if scenario and type(raw) is int:
        if not 0 <= raw <= maximum:
            raise InputError(field, f'Use a value from 0 to {maximum}.')
        raw = str(raw)
    if type(raw) is not str:
        raise InputError(field, 'Send decimal text with its original digits.')
    if len(raw) > MAX_CHARS:
        raise InputError(field, 'The exact method supports up to 160 characters.', 'UNSUPPORTED')
    match = (SCIENTIFIC if scenario else PLAIN).fullmatch(raw)
    if not match:
        raise InputError(field, 'Use digits and a decimal point only, without spaces or grouping.' if not scenario
                         else 'Use an unsigned decimal, optionally followed by e and an integer exponent.')
    whole, fraction = match[1], match[2] or ''
    digits = whole + fraction
    exponent = int(match[3] or '0') if scenario else 0
    scale = len(fraction) - exponent
    if len(digits) > MAX_DIGITS or max(abs(exponent), abs(scale)) > MAX_SCALE:
        raise InputError(field, 'This method allows 128 digits and exponent and scale magnitudes up to 128.',
                         'UNSUPPORTED')
    # At most 256 decimal digits before the magnitude test. No approximate conversion.
    num = int(digits) * 10**max(0, -scale)
    den = 10**max(0, scale)
    if num > den * maximum or positive and not num:
        raise InputError(field, f'Use a {"positive" if positive else "nonnegative"} value up to {maximum}.')
    left, right = divmod(num, den)
    text = str(left)
    if right:
        text += '.' + str(right).zfill(scale).rstrip('0')
    common = gcd(num, den)
    return Value(num // common, den // common, text)


def decimal_identity(value):
    """Exact fixed-point identity for admitted finite Decimal-like values."""
    from decimal import Decimal
    dec = Decimal(str(value))
    if not dec.is_finite():
        raise ValueError('A finite decimal is required.')
    if not dec:
        return '0'
    raw = format(dec, 'f')
    return raw.rstrip('0').rstrip('.') if '.' in raw else raw


def minor(num, den):
    """HALF_UP to signed hundredths, away from zero on either exact tie."""
    if den <= 0:
        raise ValueError('A positive denominator is required.')
    amount, rem = divmod(100 * abs(num), den)
    rounded = amount + (2 * rem >= den)
    return -rounded if num < 0 else rounded


def money(cents):
    major, rest = divmod(abs(cents), 100)
    return ('-' if cents < 0 else '') + f'{major}.{rest:02d}'


def ratio(num, den):
    return money(minor(num, den))


def cash_cents(value):
    """Internal source values are whole IDR or already at cent precision."""
    from decimal import Decimal
    num, den = Decimal(value).as_integer_ratio()
    cents, remainder = divmod(num * 100, den)
    if remainder:
        raise ValueError('Cash must be stated at cent precision.')
    return cents


def bridge(cash, payment, capacity):
    result = dict.fromkeys(('cash_before_service', 'before_reserve', 'applied_reserve',
                            'final_residual', 'coverage'))
    if cash is None:
        return result
    funds, due, available = map(cash_cents, (cash, payment, capacity))
    result['cash_before_service'] = money(funds)
    if due <= 0:  # Not a zero-cost loan. Do not propose reserve for an operating gap.
        return result
    before = funds - due
    used = min(max(-before, 0), available)
    result.update(before_reserve=money(before), applied_reserve=money(used),
                  final_residual=money(before + used), coverage=ratio(funds, due))
    return result


def term(n):
    if type(n) is not int or not 1 <= n <= 360:
        raise InputError('tenor_months', 'Use 1 to 360 whole months.')
    return n


def rate(annual, *, scenario=False):
    return parse(annual, 'annual_nominal_rate_fraction' if scenario else 'annual_rate_pct',
                 1 if scenario else 100, scenario=scenario)


@dataclass(frozen=True)
class Annuity:
    numerator: int
    denominator: int
    months: int
    bound_bits: int

    @property
    def installment(self):
        return minor(self.numerator, self.denominator)

    @property
    def total(self):
        return minor(self.numerator * self.months, self.denominator)

    @property
    def status(self):
        return 'QUOTABLE' if self.installment else 'TOO_SMALL_TO_QUOTE'


@lru_cache(maxsize=64)
def _factor(a, b, n):
    # Called only after the bit check. Cache factors, never inputs tied to a person.
    if not a:
        return 1, n
    u = (a + b)**n
    return a * u, b * (u - b**n)


def price(principal, annual, months, *, scenario=False):
    """Positive principal p/q and annual percent (applicant) or fraction (scenario)."""
    n = term(months)
    if scenario:
        value = parse(principal, 'principal', SCENARIO_CAP, scenario=True, positive=True)
        p, q = value.numerator, value.denominator
    else:
        if type(principal) is not int or not 1 <= principal <= APPLICANT_CAP:
            raise InputError('principal', 'Use a positive whole-IDR amount up to 10000000000000.')
        p, q = principal, 1
    r = rate(annual, scenario=scenario)
    a, b = r.numerator, r.denominator * (12 if scenario else 1200)
    divisor = gcd(a, b)
    a, b = a // divisor, b // divisor
    bits = int.bit_length
    # The unpaid balance factor U-V is positive and < U. Include q even for tiny
    # fractional scenario principals. Net and stress each use at most 426 bits
    # per side. The remaining 8 bits cover cent scaling and a doubled remainder.
    if a:
        power = n * bits(a + b)
        top = bits(p) + bits(a) + power
        bottom = bits(q) + bits(b) + power
    else:
        top, bottom = bits(p), bits(q) + bits(n)
    bound = max(7 + bits(n) + top, bottom + 1, max(top, bottom) + 2 * 426 + 8)
    if bound > MAX_BITS:
        raise InputError('terms', 'This exact calculation exceeds the integer budget.', 'UNSUPPORTED')
    x, y = _factor(a, b, n)
    return Annuity(p * x, q * y, n, bound)
