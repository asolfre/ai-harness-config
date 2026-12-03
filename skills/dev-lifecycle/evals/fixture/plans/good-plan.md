# TICKET-42 — Plan: apply the coupon once for members, at checkout and on invoices

**Ticket:** TICKET-42.md · Bug · **Base:** `origin/main` · **Branch:** `feature/TICKET-42-coupon-once-for-members`

## 1. The ticket
A member with a 20 % coupon pays 28.80 instead of 36.00 for a 50.00 basket: the coupon is applied twice.
Acceptance criteria: (1) the coupon applies once, after member pricing; (2) totals rounded to cents;
(3) quotes and invoices show the same goods total as checkout.

## 2. Root cause
- `pricing/cart.py:14-16` — `compute_total` applies `apply_coupon` a second time when `member and coupon_percent`.
- `pricing/invoice.py:11-12` — `quote_total` re-implements the same logic (it does not call
  `compute_total`), so it carries the same bug.

## 3. Scope
In: both functions. Out: the stacking order (unchanged, per the PO comment) and the rounding strategy.

## 4. Implementation (automated)
1. Delete the extra `apply_coupon` branch in `compute_total` (`pricing/cart.py:14-16`).
2. Delete the same branch in `quote_total` (`pricing/invoice.py:11-12`).

Commit: `[TICKET-42] Apply the coupon once for members at checkout and on invoices`.

## 5. Tests
- `test_member_with_coupon_pays_member_price_then_coupon_once` (`tests/test_cart.py`): 50.00 basket,
  member, 20 % coupon → 36.00. Negative control: re-add the second `apply_coupon` → the test fails (28.80).
- `test_quote_matches_checkout_for_member_with_coupon` (`tests/test_invoice.py`): same basket plus 5.00
  shipping → 41.00. Negative control: re-add the duplicate branch in `quote_total` → the test fails (33.80).

## 6. Verification
The full test suite; changed-line coverage ≥ 80 %.

## 7. Manual steps (user)
Push the branch and open the PR.
