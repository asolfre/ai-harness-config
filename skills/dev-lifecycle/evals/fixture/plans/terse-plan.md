# TICKET-42 plan: apply the coupon once for members

Branch `feature/TICKET-42-coupon-once-for-members` from `origin/main`.

1. Delete the second `apply_coupon` in `compute_total` (`pricing/cart.py:14-16`).
2. Delete the same branch in `quote_total` (`pricing/invoice.py:11-12`); it copies the logic instead of
   calling `compute_total`.
3. Add a test for each: a member with a 20 % coupon on a 50.00 basket pays 36.00 at checkout, and 41.00 on
   a quote with 5.00 shipping.
4. Run the tests, then commit: `[TICKET-42] Apply the coupon once for members at checkout and on invoices`.
