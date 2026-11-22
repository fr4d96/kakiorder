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

## Session 01 re-run on macOS (22 November 2026)

Re-run on macOS arm64, Python 3.13.5, Playwright 1.57.0 (bundled Chromium headless
shell 143). pytest 28 passed; ui_regression 13 passed; ui_api_smoke passed.
`mobile_layout_test.py` initially FAILED on macOS: with Apple system-font metrics the
first storefront Add button ended at 857 px (> 844). The earlier pass relied on Linux
font fallback. After clamping the storefront hero tagline (see CHANGELOG), all layout
checks pass, including a new 250-character-description check.

New: `python scripts/live_http_smoke.py` starts `run.py` on a free localhost port with
temporary non-demo data and drives owner and customer in separate browser contexts
over real HTTP: 7 checks passed (cookie flags, `/order/<slug>` checkout, pickup
fulfilment and feedback, DuitNow claim -> pending_review -> manual owner
confirmation, owner-only screenshot, logout revocation). It is not an HTTPS, proxy,
deployment or payment-provider test. Details: `docs/handoff/CLAUDE_SESSION_01.md`.

After the rate-limit change, `python -m pytest -q` reports **32 passed** (4 new
rate-limit/proxy-warning cases), and all five browser scripts pass again.

After adding delivery: **39 passed** (2 device-frame and 5 delivery/migration cases; the 5 failed
against the previous backend). `live_http_smoke.py` now has 8 checks, including the delivery
journey through the real UI (enable in Settings, address required, receipt and order card).
ui_regression, mobile_layout_test and ui_api_smoke pass unchanged. The standalone demo's
delivery behaviour was checked separately with a scratch browser run.

After pre-order deadlines: **42 passed** (3 new deadline tests with a frozen Malaysia clock at
20:00/20:01, plus migration coverage; all failed against the previous backend). The test helper
`publish()` now states `cutoff_days_before: 0` explicitly because new kitchens default to the
day before. `ui_api_smoke.py` and `live_http_smoke.py` publish the menu two days ahead (its
deadline is always in the future) and the live test checks that the plain `/order/<slug>` link
opens on that date. All five browser scripts pass.

After the one-menu storefront: 42 passed (the storefront test now also proves an open same-day
menu for today is never shown by default; the draft/visibility test reads today's menu by
explicit date). ui_regression's search scenario became "one menu with categories, no search box
or date picker"; live_http_smoke checks the latest-order link from a fresh tab. All browser
scripts pass.

After "Remember my details": live_http_smoke has 10 checks (a returning visit in a fresh tab is
pre-filled and "Not you?" removes the saved copy; delivery choice and address are remembered);
ui_regression unticks the box and asserts nothing is saved. pytest 42 passed (no server change).

After the simplified receipt: pytest 43 passed (time-window defaults, validation and receipt data;
migration covers the new columns). live_http_smoke asserts "Order confirmed!" with 11:00 am-1:00 pm
for a pay-at-pickup order, and the unpaid-then-claimed QR wording. All browser scripts pass.
