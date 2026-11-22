You are taking over my existing project, kakiorder, as the lead full-stack engineer and mobile-first product engineer. Continue the working code in this folder; do not rebuild it from scratch.

## 1. Immediate assignment

Make the project easy to continue developing in Claude Code. First inspect the repository, run the app and tests, verify the existing mobile workflows, and produce a practical technical handoff and prioritised implementation plan. Fix reproducible setup issues or small regressions that block this baseline, with tests. Do not implement the entire roadmap, deploy publicly, integrate a paid service, or change the architecture in this first session.

Start with the supplied files instead of asking me to repeat decisions already recorded. Use the actual code as the source of truth. When documentation and implementation disagree, identify the discrepancy explicitly.

## 2. Product context

The name is kakiorder. It helps Malaysian food businesses publish daily menus and let customers order from a shared link or ordering QR code. Owners need to manage portions, prepare food, track orders and payments, and understand dishes customers like or dislike.

The priority is MOBILE FIRST for both owner and customer. This is a responsive web app, not a desktop dashboard squeezed onto a phone and not a request for native iOS/Android apps. Keep desktop functional, but optimise the phone workflow first. Currency is Malaysian ringgit, stored as integer sen. Business dates and cutoffs use Asia/Kuala_Lumpur. The current service is pickup-only.

## 3. Read before changing anything

Read CLAUDE.md, README.md, docs/MOBILE-FIRST.md, docs/MACOS.md, docs/OPERATIONS.md, docs/DEPLOYMENT.md and docs/TESTING.md. Then read docs/handoff/PROJECT_CONTEXT.md, CURRENT_STATE.md, ROADMAP.md, PAYMENTS.md, ACCEPTANCE_TESTS.md and MIGRATION_AND_VERIFICATION.md.

Inspect run.py, requirements files, pytest.ini, server/app.py, server/core.py, server/seed.py, static/app.js, static/app.css, static/api.js, static/demo.js, tests/test_api.py and the browser scripts. Use docs/screenshots/ as visual references, not proof of unimplemented features. Historical releases in the parent reference/ directory are not the active source.

## 4. Preserve the working stack and features

The stack is Python/FastAPI/Uvicorn, SQLite and plain HTML/CSS/JavaScript. There is no required Node/npm frontend build. Preserve this unless you demonstrate a concrete need for a change and obtain approval first.

Keep business registration and login, tenant isolation, daily menus, photo upload, CSV import, copying menus, publishing and cutoffs, portion limits, order links and ordering QR codes, customer search and category filters, cart/checkout, private receipt links, payment claims, manual verification, pay-at-pickup, fulfilment, prep lists, exports, analytics and completed-order feedback working.

The standalone HTML demo and the server-backed app are separate modes. The demo uses fictional browser-local data and must never process real payments. Do not fix only the demo while leaving the production API broken.

## 5. Mobile experience requirements

Preserve the owner's five bottom destinations: Today, Orders, Menu, Payments and More. Orders and payments should use readable cards rather than wide tables. Menu editing should be practical from a phone. Customers should have an obvious sticky cart, clear totals, usable bottom-sheet checkout, visible validation and an accessible receipt/status flow.

Design and test small screens first: 320, 360, 390 and 430 CSS pixels, then tablet and desktop. Aim for at least 44-pixel primary touch targets and 16-pixel form text. Maintain safe-area spacing, keyboard usability, visible primary actions, sensible focus, readable contrast, reduced-motion support and no unintended horizontal scrolling.

Cover empty, loading, error, slow-connection, stale-data, sold-out and retry states. Do not assume a smaller viewport test proves software-keyboard behaviour. Verify real iOS Safari and Android Chrome when available, and say clearly when they were not tested. The existing manifest does not mean offline ordering or push notifications exist.

## 6. Payments: do not misrepresent the current system

Current payment support is a merchant-uploaded DuitNow QR, customer reference/screenshot submission, and owner review against the actual merchant transaction record. It is NOT an automatic TNG gateway integration. The ordering QR and payment QR have different purposes.

Keep unpaid, awaiting verification, manually verified and rejected states truthful. A screenshot, customer click, return URL or browser timer is never sufficient to mark a real transaction paid. Paid order value, provider settlement and money deposited in the bank are different measures.

For a future automatic integration, recommend one suitable Malaysian provider after checking current official documentation, merchant eligibility, fees, same-phone checkout, webhook authenticity, refunds and settlement reporting. Do not invent credentials, provider capabilities or successful transactions. Build a provider-neutral boundary and labelled sandbox tests before live use.

Any eventual design must address exact order/merchant/amount/currency matching, authentic server-side notifications, duplicate and out-of-order events, idempotency, retries, late payments, refunds, payment exceptions and payout reconciliation. Keep manual verification as a clearly labelled fallback. Never collect multiple businesses' funds into an ordinary platform account without an approved arrangement.

## 7. Future priorities, not claims of completed features

Launch foundations: reliable payment transaction records and confirmation, cancellation/refund workflows, account recovery, named staff permissions, backups, monitoring, privacy controls and payment exceptions.

Owner convenience: pickup time slots with portion-based capacity, a reusable dish library with stable dish identities, weekly menu planning, structured add-ons, walk-in/phone orders sharing the same stock, and order/customer alerts. A prep list already exists: improve it rather than rebuilding a second one.

Useful reporting: separate reserved, confirmed, prepared and collected portions; distinguish service date from payment date and payout date; track sell-through and leftovers; show feedback sample sizes; add estimated dish contribution only when costs are supplied. Never equate low sales or missing feedback with dislike.

Later options: daily summaries, favourites/reorder, loyalty, bundles, office group ordering, kitchen labels, shopping lists and forecasting once data quality supports it. Treat tax/e-Invoice requirements as dependent on the merchant's applicable obligations, not as universally optional.

## 8. Run and test the baseline

Check the Python interpreter. Use Python 3.11+ and preferably 3.13 to match the baseline. Create a local virtual environment and install requirements-dev.txt; do not alter global packages unnecessarily. Run python -m pytest -q. The provided pytest.ini intentionally keeps standalone browser scripts out of backend test collection.

Install Playwright 1.57.0 and Chromium when available, then run python scripts/make_demo.py, python scripts/ui_regression.py, python scripts/mobile_layout_test.py and python scripts/ui_api_smoke.py. The demo builder writes ../kakiorder-demo.html and browser tests write ../previews/. The app's checked-in demo.html is a separate release snapshot.

Start the sample server with python run.py --demo. Use synthetic data and a temporary KAKIORDER_DATA when isolation is needed. Existing handoff evidence records 28 backend tests, 13 mobile interaction scenarios, 80 layout combinations and a 25-call in-process API smoke test passing. Re-run them; do not present these historical results as your own current verification.

The API smoke test uses TestClient, not a real network. Add or perform a real HTTP/browser smoke check when practical, without claiming it certifies HTTPS, production cookies or a live gateway.

## 9. Data and engineering guardrails

Inspect git status first when this folder is a repository. Preserve unrelated work. Do not initialise, commit, push or change remotes without asking. Do not delete business data, regenerate the signing secret, rotate payment destinations or reset the database. The bundle contains no real data; any data I created previously must be backed up and migrated separately, including hidden .secret and uploaded files.

Preserve server-authoritative prices, transactional stock, checkout idempotency, business isolation, private receipt access, order-state rules and feedback eligibility. Use integer money and explicit time-zone handling. Do not weaken tests to hide failures or remove functionality to simplify a redesign.

Use small reviewable changes, clear validation, safe error handling and regression tests. Keep secrets out of source and frontend code. Do not assume .env loads automatically; inspect the supplied configuration. Research changing dependency/provider facts from official sources rather than silently upgrading packages. Ask before irreversible, paid, public or architecture-changing actions; otherwise proceed with safe local work and state assumptions.

## 10. First-session deliverables

Give me a clear summary of the architecture and verified existing features; exact Mac run/test commands; actual results and blocked checks; reproducible issues ordered by severity; any small fixes and changed files; and a phased next-work plan with acceptance criteria.

Record the findings in docs/handoff/CLAUDE_SESSION_01.md. Update README or other docs only where your verified changes require it. Separate what works, what is mocked, what is untested, and what needs merchant credentials or a product decision. Recommend one narrowly scoped next implementation task rather than automatically tackling everything.

Begin by reading the supplied context and auditing the existing mobile-first app.
