# Claude Code session 01 - 22 November 2026

- Storefront hero tagline (business description) is clamped to two lines on phones
  and three on desktop. A long description can no longer push the menu down, and
  the first dish's Add button is visible at 390x844 with Apple system fonts.
- `scripts/mobile_layout_test.py` checks a 250-character description stays clamped.
- New `scripts/live_http_smoke.py`: production UI over real HTTP to a local server.
- Optional kitchen-run delivery: businesses turn on "Offer delivery" in settings;
  checkout offers Pickup or Delivery and delivery requires an address (server-validated,
  10-300 characters). Address shown on receipt, order cards, details sheet (Open in Maps)
  and as two new last columns in the CSV export. Additive, idempotent schema migration
  (`migrate()` in `server/core.py`); old orders read as pickup. Demo adapter kept in step.
- Pre-order deadlines: each menu date closes "N days before at HH:MM" (Malaysia time). New
  kitchens default to the day before at 20:00; owners set the default in settings and can
  change any date in Menu. Customer links (no ?date) open on the next published menu still
  taking orders. Storefront shows "Menu for Tue, 24 Nov - Order by Mon, 23 Nov, 8:00 pm".
  Additive migration; existing dates keep their same-day cutoff. Demo kept in step.
- Simpler receipt: "Order confirmed! Thank you for ordering" plus the delivery/pickup day and the
  kitchen's time window (new setting, default 11:00 am-1:00 pm); no step tracker or status badge.
  Unpaid QR orders say "Complete your payment below to confirm your order" instead.
- Remember my details: returning customers' checkout is pre-filled from their own phone
  (name, phone, pickup/delivery and address; per kitchen; on by default; "Not you?" clears;
  unticking saves nothing). No accounts, no server-side customer lookup.
- Customer storefront shows one menu: the next date from tomorrow onward still taking
  orders (never today's). Removed the customer search box, Today/Tomorrow chips and date
  picker. "Track your latest order" now survives closing the browser and shows the menu
  date. Deadline choices are 1-3 days before (existing same-day dates still display).
- Dev-only iPhone 17 device-frame preview at `/dev/iphone-17`, enabled with
  `KAKIORDER_DEVICE_FRAME=1` (allows same-origin framing only; refused in production).
- Rate limits for checkout, payment claims, feedback and uploads now apply per
  client IP *per business*; a retried checkout that already created its order is not
  counted; production mode warns when `TRUSTED_PROXY_IPS` is empty. Limit values,
  API, schema and payment behaviour are unchanged. Audit and plan:
  `docs/handoff/CLAUDE_SESSION_01.md`.

# Mobile-first redesign - 22 November 2026

The customer storefront and complete owner workspace have been redesigned around
phone-sized screens. The FastAPI backend, API contract, SQLite schema and existing
merchant/manual-payment model are unchanged.

## Included

- Five-tab owner bottom navigation: Today, Orders, Menu, Payments and More.
- Card-based orders and payments with directly accessible actions.
- Preparation list combining paid orders and pay-at-pickup orders; unverified
  QR reservations remain excluded.
- Daily menu shortcuts, availability switches, anchored add-dish and save actions,
  and menu-management tools in a mobile sheet.
- Searchable customer menu, category filters, inline quantities and an anchored
  cart action. Checkout details survive a return to the cart in the same session.
- Native modal sheets with independent scrolling and reachable actions.
- Manual verification labels, payment-reference search, and a clear distinction
  between confirmed order value and bank payouts.
- Larger tap targets, labelled controls, phone keyboard hints, safe-area spacing,
  reduced-motion support and responsive tablet/desktop enhancements.
- Same-session receipt tracking, connectivity feedback and home-screen metadata.
- Mac installation, same-Wi-Fi phone testing and compatible-upgrade documentation.
- Browser regression tests, verification reports and rendered screen previews.

This release does not add an automatic TNG gateway, refunds, bank settlement
tracking, offline transactions, push notifications, scheduled pickup slots or a
native mobile application. A home-screen shortcut still needs the running server
and a network connection. See docs/TESTING.md for test scope and limitations.

## Upgrade

Stop the previous server and back up its complete data folder, including hidden
files. Extract this release to a new directory. Set KAKIORDER_DATA to your existing
data directory, or copy that full data directory into the new project. Follow
docs/MACOS.md. No database migration is required.
