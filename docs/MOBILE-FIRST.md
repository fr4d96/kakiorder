# kakiorder: mobile-first redesign

Release: 22 November 2026. This is a functional interface rebuild, not a static mock-up.

## Navigation and everyday work

The phone is the default layout. CSS begins with a single-column small-screen
experience; tablet and desktop enhancements use minimum-width media queries.

The owner has five persistent bottom destinations: Today, Orders, Menu, Payments
and More. Customer insights and kitchen/payment settings are inside More. Desktop
screens gain a left navigation rail; they do not determine the phone layout.

Today prioritises manually confirmed paid order value, payment claims that need
review, shortcuts, active orders and then the seven-day portions chart. Orders and
payments use readable cards, not horizontally scrolling tables. Order status
transitions can be performed directly from a card where permitted by the backend.

Daily menus use stock cards, a quick availability switch, Today/Tomorrow shortcuts,
a native date picker, a fixed Add a dish action and an editable order deadline (1-3 days before, at a time). CSV import
and copying a previous date are in Menu tools. Publishing remains explicit.

## Prep list

Open Orders > Prep list. Counts aggregate dish quantities in orders whose status
is new or preparing, provided that the payment is confirmed OR payment is due at
pickup. Unverified DuitNow QR orders are excluded. Ready, completed and cancelled
orders are also excluded. Each dish distinguishes confirmed-paid quantities from
pay-at-pickup quantities. Customer kitchen notes are shown with their order.

This is a working aggregation of existing order data. It is not a pickup-slot
scheduler, an ingredient inventory system or a forecast. It adds no database tables.

## Customer flow

The storefront now has compact kitchen information, pickup details, one menu (the next
one still taking orders; no day shortcuts, date picker or search, since daily menus are small), category filters, food cards, inline quantity controls and a fixed cart
action on phones. Cart and checkout open in scrollable bottom sheets with anchored
actions. Checkout fields are retained in memory when returning to edit the cart.
Returning customers are pre-filled from details saved only on their own phone ("Remember my
details", per kitchen, cleared with "Not you?"); there are no customer accounts.
The last private order link ("Track your latest order", labelled with its menu date) is kept
in that phone's browser storage, so it survives closing the browser. It is not a
cross-device order-history account.

The separate payment transaction claim form, receipt status timeline and
completed-order feedback flow are retained. The sample kitchen never processes a
real payment. Original food illustrations remain placeholders for merchant photos.

## Payment truthfulness

The payment screen explicitly says Manual verification. Confirmed totals mean
orders manually marked as received by the owner. They do not represent an automatic
TNG/bank confirmation or a payout reconciliation. Search matches order/customer
information as well as submitted and owner-verified transaction references.

No gateway was integrated as part of the visual redesign. Payment references,
statement confirmation, private screenshots and backend payment/order guardrails
remain in place. Never approve an actual payment based solely on a screenshot.

## Interaction and browser details

- Main controls are designed around 44-50 CSS-pixel targets; phone order controls
  were measured by the layout test. Read-only metadata is intentionally smaller.
- Inputs use 16-pixel text, with telephone and numeric input hints where appropriate.
- Fixed navigation/actions use safe-area insets. Dialogs use dynamic viewport
  heights, an independently scrollable body, visible close controls and native
  modal focus containment. Focus is moved to the heading to avoid opening the
  keyboard before the customer chooses an input.
- Keyboard focus styling, semantic headings, form labels, live notices and reduced
  motion support are retained. These are not a full accessibility certification.
- Connection failure messaging distinguishes a stale view from a successful refresh.
  Live operations require connectivity. No offline payment or order queue is used.
- The web manifest and application icons support a home-screen shortcut where the
  browser offers it. There is no service worker, offline commerce or push service.
- Native link sharing is offered on supported browsers for a non-local public URL,
  with copying/WhatsApp options retained. Local preview links are clearly identified.
- The checkout retry marker compares the exact submitted payload rather than
  requiring SubtleCrypto. Random idempotency keys remain generated with browser
  crypto APIs. An incomplete attempt's name/phone/order payload lives in that tab's
  session storage until success or session end; it is not an authentication token.

## Existing installations

The Python backend, API routes and database schema have not been changed. Stop the
old process and back up the entire private data directory (including .secret)
before installing. Keep using that directory with KAKIORDER_DATA, or carefully
copy the full backup into the new project before first launch. Do not overwrite
business data with sample data. The new ZIP contains no business database.

See MACOS.md for local use and phone testing. Deployment still requires a public
HTTPS server, persistent storage, backups and a merchant-issued QR.

## Verification

See TESTING.md for the executed commands, results and limitations. Browser coverage
uses Chromium and viewport/touch emulation. Physical iPhone/Android devices and
Safari/WebKit were not available for certification. Test on your actual devices
before live customer use, especially photo selection, keyboard behavior, sharing,
home-screen shortcuts and QR payment handoff.

## Design references

Checked during the redesign on 22 November 2026:

- Small-screen-first responsive layout: https://web.dev/articles/responsive-web-design-basics
- Touch and accessible responsive design: https://web.dev/articles/accessible-responsive-design
- Safe-area environment variables: https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/env

These references inform the interface approach; they do not certify this app.
