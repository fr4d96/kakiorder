# Current implementation and boundaries

Verified against the supplied mobile-first source on 22 November 2026. This is a
source/code-and-test snapshot, not an external security or financial certification.

## Implemented

| Area | Working scope |
| --- | --- |
| Accounts | Business registration/login/logout; isolated business data; demo login only when enabled |
| Menus | Per-day dishes, photos, categories, prices/stock, visibility, publish, per-date order deadline (N days before at HH:MM; default day before 20:00), next-open-menu link, CSV import, copy day |
| Customer ordering | Public business link, ordering QR, one next-orderable menu (no search or date picker), categories, cart, stock-checked checkout, notes, private receipts |
| Payment review | Uploaded merchant QR; reference and optional screenshot; owner confirm/reject; pay-at-pickup |
| Fulfilment | New, preparing, ready, completed and cancellation under existing payment guards |
| Delivery | Optional per business; checkout choice Pickup/Delivery; address required server-side; shown on receipt, order cards, details sheet (Open in Maps) and CSV export |
| Prep list | Aggregated new/preparing dishes from paid orders or payment-at-pickup orders; excludes unverified QR orders |
| Owner mobile UI | Five bottom tabs, order/payment cards, edit sheets, sticky actions, Today/Tomorrow shortcuts |
| Reporting | Selected-day summary, 7-day portions/preferences, completed-order feedback, CSV order export |
| Browser demo | Self-contained HTML with fictional local data; no server or real payments |
| Assets/docs | Food/brand SVGs, app icons, manifest, Mac/deployment/operations guidance, regression scripts |

## Important implementation details

- Money is an integer number of sen, not floating-point RM.
- Prices and stock are enforced by the server. Checkout has idempotency protection.
- Receipt access uses a signed private token; payment images are owner-restricted.
- Verified payment references are unique within a business.
- Order lines preserve name/price snapshots. Historical preferences are currently
  grouped by saved dish name, not by a permanent cross-date dish identity.
- The prep list excludes ready/completed/cancelled orders as well as unpaid QR orders.
- Portions ordered includes non-cancelled reservations, not only paid sales.
- Paid order value is reported by the menu/service date, not a separate cashbook date.
- Unclaimed/rejected QR reservations can expire; pending payment claims do not simply
  expire. Pay-at-pickup reservations need operational management.
- Pending/paid orders cannot just be cancelled through the existing status endpoint.
  Paid-order cancellation needs a separately managed refund; refunds are not built.
- Demo/browser state is not the production data store and does not sync across devices.
- The receipt is a short confirmation (no step tracker) with the kitchen's delivery/pickup window
  (`service_start`/`service_end`, default 11:00-13:00). Unpaid QR orders are not called confirmed.
- "Remember my details" keeps name, phone, pickup/delivery choice and address in the customer's
  own browser storage per kitchen (no server copy, no phone-number lookup); "Not you?" clears it.
- "Track your latest order" is kept in the customer's browser storage on that phone (labelled with
  the menu date), so it survives closing the browser; it is not a customer account or cross-device.

## Not implemented

Automatic TNG/gateway confirmation, dynamic per-order payment QR integration,
payment-provider webhooks, a payment-attempt/refund/settlement ledger, automated bank
reconciliation, refunds, pickup slots/capacity, reusable master dishes, priced
modifiers, manual counter-order entry, staff roles, password recovery, email
verification, MFA, transactional messaging, push, offline ordering, ingredient stock,
loyalty, courier/zone-based delivery (only kitchen-run delivery with a customer address exists),
tax calculation and MyInvois integration.

A manifest exists, but there is no service worker. Do not advertise offline ordering,
background sync or push notifications. No live domain or production service is provided.

## Review risks before launch

The SQLite/local-files design is for an initial single-instance deployment, not
horizontal scaling. Test load, backups/restores and the reverse-proxy configuration
before relying on it. Auth recovery, staff accountability, retention/privacy
processes and operational monitoring need further work. Test real phone browsers,
file selection, QR/payment handoff and software keyboards.

The current UI/API integration test uses an in-process bridge. It does not verify
actual HTTP networking, browser cookie behaviour, TLS or a payment provider. Do not
convert the existing passing tests into a blanket production-readiness claim.

## Handoff-only addition

`pytest.ini` now restricts collection to `tests/test_*.py`. Previously a bare
`python -m pytest -q` also imported `scripts/mobile_layout_test.py`, which launches a
browser immediately and requires a generated sibling demo. That made clean-project
backend testing depend accidentally on browser setup. No runtime code was changed.
