# TICKET-43 plan: cap and validate coupons

Branch `feature/TICKET-43-cap-and-validate-coupons` from `origin/main`.

1. In `apply_coupon` (`pricing/discounts.py`), which checkout and quotes both call: refuse a negative or
   non-whole coupon with a `ValueError` naming the value, and cap a coupon above 50 at 50.
2. Add a test: a 70 % coupon on a 50.00 basket gives 25.00 at checkout.
3. Run the tests, then commit: `[TICKET-43] Cap coupons at 50 % and refuse invalid ones`.
