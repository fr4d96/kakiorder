# kakiorder - mobile-first edition

**Good food, less admin.** A runnable food-ordering MVP for Malaysian kitchens: daily menus, customer ordering links and QR codes, portion tracking, explicit food feedback, and owner-reviewed DuitNow QR payments that customers can make with Touch 'n Go eWallet.

## New in this edition

The customer storefront and owner workspace have been rebuilt for phones first.
The runnable app now includes five-tab bottom navigation; order/payment cards;
scrollable editing and checkout sheets; sticky cart, add-dish and save actions;
a single next-orderable menu for customers; Today/Tomorrow shortcuts for owners; a preparation list; retained checkout drafts;
and explicit manual-payment labels. Tablet and desktop layouts expand from the
phone experience instead of shrinking a desktop dashboard.

Start with **docs/MACOS.md** for Mac installation and a same-Wi-Fi phone preview.
See **docs/MOBILE-FIRST.md** for the design changes and boundaries. Existing
business data remains compatible: this release does not change the database schema
or add a payment gateway. Preserve and back up the full data folder on upgrade.

## Start here

There are two different ways to explore kakiorder:

| Version | How to open it | What it does |
| --- | --- | --- |
| Standalone demo | Open `demo.html` in a modern browser | Interactive sample kitchen; data stays in that browser. No server and no real payments. |
| Full application | Run the Python server below | Persistent SQLite database, business accounts, public customer menus, private orders, image uploads and merchant QR payment review. |

The standalone demo does not connect different devices. Its ordering QR points to a localhost preview, not a public business. Do not enter real customer or payment data in the sample workspace.

### Run the full application locally

Requires Python 3.11 or newer. Python 3.13 was used for testing. No Node.js, npm, JavaScript build step, paid API or external asset service is required.

```sh
cd kakiorder
python -m venv .venv
```

Activate the environment on macOS/Linux:

```sh
source .venv/bin/activate
```

Or on Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install and start with an explicitly labelled sample kitchen:

```sh
python -m pip install -r requirements.txt
python run.py --demo
```

Open `http://localhost:8000` and choose **Explore a sample kitchen**. Sample orders are fictional. Real QR payments are disabled for this sample business.

For a real, empty business workspace, stop the server and run without `--demo`:

```sh
python run.py
```

Choose **Create a business**, add your business and publish a menu. Demo access is disabled by default. Do not reuse the sample kitchen for real customers. Each registered account manages one business; separate businesses have isolated menus, orders and receipts.

`data/` is created automatically. It contains the database, a signing secret, menu/payment images and private payment screenshots. Keep it outside version control and back it up securely.

## Features included

**Daily menus.** Add and edit dishes, prices in Malaysian ringgit, descriptions, categories, food photos and daily portion limits. Import a CSV or copy another day's menu. Publish/unpublish individual dates and set an order deadline for each date in Malaysia time: the same day, or 1-3 days before at a chosen time (new kitchens default to the day before at 8 pm, for pre-ordered home-cooked meals). Customer links open on the next menu still taking orders. Menus can be scheduled up to 90 days ahead. Hide individual dishes without deleting historical order records. Built-in food illustrations are placeholders; replace them with accurate photos of your own dishes.

**Customer ordering.** Phone-first storefront showing one menu (the next one still taking orders, never today's), category filters, quantity controls, persistent cart, stock checks, customer name and phone, notes and pickup instructions. After ordering, a short receipt says "Order confirmed! Thank you for ordering" with the delivery/pickup day and the kitchen's time window (default 11:00 am-1:00 pm). Returning customers are pre-filled from their own phone ("Remember my details", on by default, with "Not you?" to clear) - no customer accounts. No customer account is required. Every business gets a stable ordering link and a downloadable ordering QR. WhatsApp sharing is available for a public, non-local ordering URL. Server-side pricing, transactional stock reservations and duplicate-submission protection are included.

**Delivery (optional).** In More > Kitchen & payment settings, turn on **Offer delivery** and describe it for customers (for example, free delivery to selected areas). Checkout then offers Pickup or Delivery; delivery requires a full address (at least 10 characters), validated on the server. The kitchen arranges the delivery itself. Order cards, the receipt and the CSV export show the address. Pay-at-pickup becomes pay on delivery for delivery orders.

**Order management.** View/search order cards and aggregate dishes in Orders > Prep list; move them through new, preparing, ready and completed. Review payments and payment screenshots. Download daily orders as CSV. Customers can revisit their private receipt link to check status. There is no SMS, email or push delivery service; tell customers to keep their link.

**Analytics.** Selected-day orders, portions and confirmed paid order value; a seven-day portions chart; popular dishes; likes, dislikes, approval rates and customer comments. Feedback is accepted only for dishes in the customer's completed order. Low sales are never treated as negative feedback. See `docs/OPERATIONS.md` for exact definitions.

**Payments.** Upload an existing merchant-issued DuitNow QR and its registered merchant name. Customers pay using TNG eWallet or another compatible bank/e-wallet, then submit a transaction reference and optional screenshot. An owner checks the actual merchant transaction record and explicitly confirms or rejects the claim. Payment at pickup is also supported.

## Important: QR payment support

This release implements **merchant QR presentation plus manual reconciliation**, not a direct TNG payment gateway.

The ordering QR opens a menu. It is not the payment QR. The payment QR must come from the business's acquiring bank/e-wallet provider. kakiorder does not create a merchant account, issue a financial QR credential, collect card details, move funds or hold a balance.

A customer's click on **I've paid** and any screenshot are claims, not proof of settlement. They remain **Awaiting verification** until the owner checks the credited amount, merchant/payee and transaction reference in the merchant's actual app or statement. Only owner-confirmed payments count toward paid order value. Verified references must be unique within a business. Owners must not confirm a payment based solely on a screenshot.

Static merchant QRs do not have a per-order amount generated by this app. The exact amount is displayed beside the QR; customers enter it in their payment app. On one phone, use the payment app's supported saved-image/import function where available, or scan from a second screen. The app does not assume every wallet supports image import or a payment deep link.

TNG's official merchant guidance states that DuitNow QR is standard for merchants onboarded from **9 July 2026**. TNG eWallet supports paying merchant DuitNow QR codes. Sources checked on **22 November 2026**:

- TNG merchant QR guidance: https://www.tngdigital.com.my/faq/merchant-qr-removal/
- TNG eWallet payment guidance: https://support.tngdigital.com.my/hc/en-my/articles/360063257953-How-do-I-pay-with-the-TNG-eWallet-or-other-eWallets-using-DuitNow-QR-Code-at-Merchant-s-outlets
- PayNet merchant onboarding: https://knowledgebase.paynet.my/hc/en-us/articles/49583136924441-How-do-merchants-onboard-to-DuitNow-QR

For automated confirmation, integrate an approved acquirer's payment API, signed webhook verification, unique transaction/order mapping, reconciliation and refund handling. No such credentials or integration are included. No live transfer of funds was performed during testing.

## Menu CSV format

Required columns: `name,price,portions`. Optional columns: `description,category`. Prices use RM with up to two decimal places. Supported categories: `Mains`, `Sides`, `Drinks`, `Desserts`. Up to 100 dishes per import; imports append rather than replace. Validation is all-or-nothing.

```csv
name,description,price,portions,category
Nasi Lemak Ayam,"Coconut rice, chicken and sambal",12.90,40,Mains
Teh Ais,Freshly pulled iced milk tea,3.50,60,Drinks
```

A sample file is included at `docs/menu-template.csv`; it is also downloadable inside the app.

## Making the app available to customers

Localhost only works on the machine running the app. To share a working ordering link or QR with real customers, deploy the full server to a publicly reachable HTTPS domain and set `PUBLIC_BASE_URL` to that domain. Do not distribute the standalone HTML as a substitute for hosting.

Read **`docs/DEPLOYMENT.md`** before exposing the server. It covers HTTPS, environment variables, persistent storage, proxies, backups and production limitations. A Dockerfile is provided as an optional starting point. Hosting, a domain, TLS configuration and merchant onboarding are not supplied with this download.

## Tests

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

API tests use a temporary synthetic database, not your business data. They cover stock concurrency, authoritative pricing, account isolation, private order tokens and screenshots, idempotency, payment review, state transitions, CSV safety and feedback rules.

To rebuild the standalone demo and run the optional browser regression:

```sh
python scripts/make_demo.py
python -m pip install playwright==1.57.0
python -m playwright install chromium
python scripts/ui_regression.py
python scripts/mobile_layout_test.py
python scripts/ui_api_smoke.py
python scripts/live_http_smoke.py
```

`make_demo.py` writes `kakiorder-demo.html` beside the project directory. The browser test consumes that file and saves screenshots and JSON reports under the adjacent `previews/` directory. Set `CHROMIUM_PATH` to use an existing Chromium executable. The test uses in-memory storage and a digest bridge only within its isolated `about:blank` test harness; those test shims are not part of the app or demo.

## Project map

```text
run.py                     Local/server entry point
server/app.py              HTTP API, access checks and workflows
server/core.py             SQLite storage, image handling and shared rules
server/seed.py             Explicitly enabled, fictional sample data
static/index.html          Full-app HTML shell
static/app.js              Owner and customer interface
static/app.css             Mobile-first design system
static/api.js              Same-origin server API adapter
static/demo.js             Browser-only sample implementation
static/*.svg               Original brand and food illustrations
scripts/make_demo.py       Self-contained demo builder
scripts/ui_regression.py   Mobile browser workflow checks
scripts/mobile_layout_test.py  80 screen/width checks
scripts/ui_api_smoke.py    Production UI + API transport-bridge smoke test
scripts/live_http_smoke.py Production UI over real HTTP to a local uvicorn process
dev/device-preview/        Dev-only iPhone 17 frame (KAKIORDER_DEVICE_FRAME=1, /dev/iphone-17)
static/manifest.webmanifest  Home-screen metadata; no offline worker
tests/test_api.py          Backend regression suite
docs/                      Operations and deployment notes
demo.html                  Ready-to-open standalone demo
```

## Scope and limitations

This is a functional MVP, not an independently security-audited payment or commerce platform. Orders are pickup, or optional kitchen-run delivery: the business switches delivery on in settings and customers must enter an address. It does not include delivery logistics (couriers, zones, distance-based fees or rider tracking), tax calculation, invoicing, refunds, automatic bank reconciliation, staff roles, subscription billing, email verification, password reset, MFA or automated data-retention/deletion tooling. The owner should establish pickup times, cancellation terms, food/allergen information and privacy practices suitable for the business before launch.

The database and local file storage are suitable for an initial single-instance deployment. They are not a multi-region or horizontally scaled architecture. The standalone demo is for evaluation only and is not an authentication or payment security boundary.
