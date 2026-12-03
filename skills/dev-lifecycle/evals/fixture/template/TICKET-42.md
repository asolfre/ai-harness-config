# TICKET-42 — Members are charged too little when they use a coupon

**Type:** Bug · **Status:** To Do · **Reporter:** QA

## Current behaviour
A member with a 20 % coupon buying items worth 50.00 is charged **28.80**.

## Expected behaviour
**36.00** — the 10 % member price first (45.00), then the 20 % coupon applied once.

## Acceptance criteria
1. When member pricing and a coupon both apply, the coupon is applied exactly once, after member pricing.
2. Totals are rounded to cents.
3. Quotes and invoices show the same goods total as checkout for the same basket.

## Comments
- **PO (2026-09-30):** stacking order stays as it is today — member price first, then the coupon.
