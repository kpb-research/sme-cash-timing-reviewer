# SME cash timing | executable reviewer edition

A bounded source review of Kukuh Pujo Basuki's AI-assisted SME financing preparation work. The key problem is that a business may appear profitable at the end of a period while lacking spendable cash on a specific due date. The applicant's right to use money is distinct from the reported account balance, and neither proves lender approval.

## Try it

Python 3.10 or newer; standard library only.

```sh
python3 -B -m examples.reviewer --serve
```

Open http://127.0.0.1:8767. A fictional order has IDR 18m customer receipt, IDR 7m production cost, a two-month illustrative unsecured IDR 7m loan, IDR 100k fee and IDR 2m opening free cash. When the customer pays September 29, the calculation yields a conditional plan. Change the clearing date to October 1: the September 30 debit produces a 1.6m cash gap even though closing free cash is unchanged at 12.9m. Try September 30 to see the **explicit original same-day assumption**: the customer receipt is ordered before the debit. If that ordering is uncertain, the result is conditional and must not be treated as a guarantee. Set opening cash rights to unverified: the reported 2m balance remains visible but cash availability is UNKNOWN and the calculation asks for evidence.

```sh
python3 -B -m examples.reviewer --paid 2026-09-30
python3 -B -m unittest discover -s tests -v
sha256sum -c SHA256SUMS
```

On macOS use `shasum -a 256 -c SHA256SUMS`.

## Source and boundaries

`smecash/exact.py` is one original source file byte-for-byte. `smecash/order.py`, `smecash/term_core.py` and `smecash/check.py` isolate ten original function/class ranges using disclosed new import scaffolding. `smecash/term_adapter.py` is a new synthetic unsecured-IDR adapter that calls the original schedule helpers. The scope deliberately excludes collateral review, original fixture-dependent pressure calculations and the full financing product. The original order logic is not reproduced with fabricated values; it executes through the extracted functions. Source archive identity, path, byte and range hashes are in `SOURCES.json`.

The reviewer UI and test suite are newly authored, stateless and use a different synthetic case from archived receiver evidence. Twelve test methods check timing, conditional same-day order, unknown rights, reserved loan funds, source input invariance, reconciliation, unsupported purpose and invalid inputs. Actual applicant, lender, human, native host, production deployment and full durable record acceptance remain unproven. No loan application, bank account, appraisal value or actual borrower is processed here. This is applicant-side preparation and educational engineering evidence, not credit advice or a lending decision.

[Engineering lineage](PROVENANCE.md). No additional redistribution license is granted here.
