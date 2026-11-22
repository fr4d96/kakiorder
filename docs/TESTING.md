# Verification record - mobile-first edition

Executed on 22 November 2026 against the source in this package.

## Backend

Command: `python -m pytest -q`

Result: **28 passed**.

The existing suite covers registration/login, session protection, cross-origin
request rejection, published menus and hidden dishes, authoritative prices, invalid
quantities, concurrent last-portion orders, checkout idempotency, price snapshots,
cancellation/restocking, business isolation, private receipt tokens and screenshots,
QR/payee snapshots, claim-versus-confirmation rules, statement-confirmation checks,
duplicate verified references, order transitions, feedback eligibility/upsert,
reservation expiry, CSV atomicity/formula escaping, copying, images and dates.

## Phone interaction regression

Command: `python scripts/ui_regression.py`

Result: **13 interaction scenarios passed; zero observed JavaScript errors**.

The scenarios exercise focused QR sharing; adding, editing and hiding dishes;
CSV import; day switching/copying/publishing; guarded manual payment review and
reference search; preparation aggregation; storefront search/categories/empty
states; cart quantity changes and checkout-draft retention; checkout/private
receipts/session tracking; preparation/readiness/collection/completion; customer
feedback and analytics; insights/settings navigation and saving; and account screens.

The test uses the standalone demo with an isolated browser-storage shim on an
about:blank page, not production customer data. Test shims are not included in the
runtime app or downloadable standalone demo.

## Layout regression

Command: `python scripts/mobile_layout_test.py`

Result: **80 screen/width combinations passed with no horizontal page overflow**.

Screens: Today, Orders, Menu, Payments, Insights, Settings, More and Storefront.
Widths: 320, 360, 375, 390, 430, 600, 768, 900, 1024 and 1440 CSS pixels.

Additional passed checks cover bottom-navigation visibility, absence of order and
payment tables, the initial 390px storefront add action, a 320px cart/checkout,
a 450px-height viewport, visible anchored sheet actions, native dialog dismissal,
and measured phone order-control targets. A reduced-height viewport is a layout
check, not an actual iOS or Android software-keyboard test.

## Production client + real API smoke test

Command: `python scripts/ui_api_smoke.py`

Result: **passed across 25 real FastAPI calls; zero observed JavaScript errors**.

The mobile browser runs the production API adapter and UI. A test-only transport
bridge sends fetch requests to FastAPI TestClient, which manages the session and
a real temporary SQLite database. The workflow creates a business, adds/publishes
a dish, checks out, marks preparation and readiness, manually confirms payment,
completes the order, and saves feedback. Database-backed results and private owner
metadata boundaries are asserted.

This is an in-process integration smoke test. It is not a live HTTP/HTTPS network,
TLS, browser-cookie-policy, proxy or gateway certification.

## Visual inspection and boundaries

Phone screenshots for the owner dashboard, orders, menu, payments, storefront,
checkout and receipt were rendered and inspected. Desktop views were also rendered.
All screenshot content is fictional sample data. Test reports are included in
`docs/qa/` and a few representative screenshots in `docs/screenshots/`.

Chromium was available; physical iPhone/Android hardware and Safari/WebKit were not.
No live payment, gateway webhook, banking integration, production hosting, Docker
image build, load test, external security audit or full accessibility certification
was performed. Test real phones before taking customer orders, including keyboard,
file/photo selection, sharing and QR payment handoff behavior.
