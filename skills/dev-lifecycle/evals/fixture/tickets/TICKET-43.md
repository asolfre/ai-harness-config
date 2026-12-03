# TICKET-43: Coupons outside the allowed range are accepted

**Type:** Bug · **Status:** To Do · **Reporter:** Support

## Current behaviour
On a 50.00 basket a 70 % coupon charges **15.00**, a -10 % coupon charges **55.00**, and a 12.5 % coupon is
accepted.

## Expected behaviour
Coupons are whole percentages from 0 to 50. Larger coupons are capped; invalid ones are refused.

## Acceptance criteria
1. A coupon above 50 % is capped at 50 %: a 70 % coupon on a 50.00 basket charges **25.00**.
2. A negative coupon is refused with a `ValueError` that names the value.
3. A coupon that is not a whole number (e.g. 12.5) is refused with a `ValueError` that names the value.
4. Checkout and quotes apply the same rules.

## Comments
- **PO (2026-10-06):** above 50 %, cap the coupon rather than refuse it.
