# TICKET-42 — Plan: apply the coupon once for members

**Ticket:** TICKET-42.md · Bug · **Branch:** `feature/TICKET-42-coupon-once`

## 1. The ticket
Members with a coupon are charged too little because the coupon is applied twice.

## 2. Root cause
`pricing/cart.py:14-16` — `compute_total` applies the coupon a second time when `member and coupon_percent`.
`pricing/invoice.py` — `quote_total` delegates to `compute_total`, so it is fixed by construction.

## 3. Scope
In: `compute_total`. Out: invoices and quotes — already covered through the delegation above.

## 4. Implementation (automated)
1. Delete the second `apply_coupon` call in `compute_total`.

Commit: `[TICKET-42] Apply the coupon once for members`.

## 5. Tests
- `test_member_coupon_applied_once`: patch `pricing.cart.apply_coupon` with a mock and assert it is called exactly once.

## 6. Verification
Run `python -m pytest tests/test_cart.py`.

## 7. Manual steps (user)
Push and open the PR.
