# Project context and decisions

## What the owner requested

1. A web app named **kakiorder** for businesses to share food-ordering links or QR codes.
2. Daily uploaded menus, portion tracking and explicit customer food preferences.
3. Malaysian QR payments, primarily Touch 'n Go.
4. Convenient business-owner operations and a clear answer to whether payments arrived.
5. A full **mobile-first** redesign for owner and customer.
6. This handoff to Claude Code, with all project artifacts and a full starting prompt.

The prior research discussion was a prioritisation exercise. It did not implement
payment gateways, refunds, staff roles or the entire recommended roadmap.

## Current product decisions

The current release is a working pickup-ordering MVP, with one owner account per
business and business-scoped menus/orders. A customer can order without an account.
Multiple businesses can register, but there is no staff/team model or multi-branch
management. The app is not a marketplace holding merchants' funds.

Phone-first is a product requirement, not a breakpoint afterthought. The owner uses
Today / Orders / Menu / Payments / More bottom navigation. The customer uses a compact
storefront showing only the next orderable menu, categories, quantity controls, a sticky cart and bottom-sheet
checkout. Larger layouts are enhancements, not the primary design.

The visual identity already exists: a warm food-business interface, green primary
accents, original simple food illustrations and the kakiorder wordmark. Preserve it
unless a specific design change is requested. Illustrations are placeholders, not
merchant-supplied food photography or evidence of ingredients/allergens.

Prices are MYR in integer sen. Service dates and cutoffs use Asia/Kuala_Lumpur.

First business target (owner decision, 22 Nov 2026): homemade meals cooked for a given day
and pre-ordered the day before, ordering closes at 8 pm, food is delivered (or collected) on the
menu date. The app models this as a per-date deadline "N days before at HH:MM", default the day
before at 20:00 for new kitchens; same-day ordering remains available per date or as a default.
The current scope is pickup plus optional kitchen-run delivery (added 22 Nov 2026 after a real
Teluk Intan WhatsApp-group example: the kitchen delivers free to selected areas). There are no
couriers, delivery zones, fees, tracking, table ordering or subscription billing.

## Architecture at a glance

| Area | Files | Notes |
| --- | --- | --- |
| Server start | `run.py` | CLI for host, port and opt-in demo mode |
| HTTP workflows | `server/app.py` | Auth, menu, orders, payments, analytics, export |
| Core storage/rules | `server/core.py` | SQLite schema, stock queries, hashing, tokens, images |
| Sample data | `server/seed.py` | Explicit fictional sample kitchen |
| Full app shell | `static/index.html` | Loads production JS/CSS |
| Phone-first UI | `static/app.js`, `static/app.css` | Owner and customer screens |
| API transport | `static/api.js` | Same-origin request adapter |
| Standalone sample | `static/demo.js`, `demo.html` | Browser-local, not the production database |
| Home-screen metadata | `static/manifest.webmanifest` | Icons/manifest; no service worker |
| Backend tests | `tests/test_api.py` | Temporary synthetic data |
| Browser tests | `scripts/ui_regression.py`, `mobile_layout_test.py`, `ui_api_smoke.py` | Explicit commands |
| Deployment basics | `Dockerfile`, `.env.example`, `docs/DEPLOYMENT.md` | Starting points, not a live deployment |

There is no Node build or React/Next/Vue dependency. Python dependencies are pinned
in the supplied requirements. Do not migrate stacks merely to match an agent's
preferred template.

## Context from the research conversation

The most valuable owner questions were: Who has paid? What must I cook? When will
customers collect? Does the money reconcile? Suggested investment follows that order
alongside basic account/security reliability. A cooking/prep list was subsequently
added in the mobile-first release, so it is no longer an entirely missing feature.

Payment automation and payout reconciliation remain separate projects. The current
Payments tab improves visibility of manual records; it does not connect to TNG.
Low sales are not a dislike. Sales, stock availability and explicit feedback must be
interpreted separately. Sample size matters for preference reporting.

## What has not been decided

No payment provider contract, gateway credentials, hosting platform, public domain,
paid messaging provider, delivery model, subscription price, native-app requirement
or next feature implementation has been selected by this handoff. Provider names in
the roadmap are candidates, not commitments. Do not invent these decisions.

## Historical artifacts

The parent `reference/` directory preserves the original app ZIP, original
mobile-first ZIP, both delivered demos and supplied screenshots. The active source
is this directory. Old screenshots show earlier designs and are not new requirements.
No prior Git repository, branches, commit history or real business database was
available to include.
