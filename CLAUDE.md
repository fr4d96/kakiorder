# kakiorder - project instructions

## Product and priorities
- Continue the existing mobile-first Malaysian food-ordering web app. Do not replace
  it with a fresh scaffold, change stacks, or make a native app without approval.
- Both owners and customers use phones first. Keep Today / Orders / Menu / Payments /
  More bottom navigation, readable cards, large touch actions and sticky cart/sheets.
- MYR amounts are integer sen; business dates use Asia/Kuala_Lumpur.
- First target: homemade meals pre-ordered the day before. Each menu date has an order
  deadline "N days before at HH:MM" (new kitchens default to the day before at 20:00); the
  menu date is the delivery/pickup day. The customer storefront shows ONE menu: the next date
  from tomorrow onward still taking orders (never today's), with no search box or date picker.
- Orders are pickup, or kitchen-run delivery when the business enables it in settings
  (customer must enter an address; no couriers, zones, fees or tracking). A future roadmap
  is not a claim that features exist.

## Read first
`README.md`, `docs/MOBILE-FIRST.md`, `docs/handoff/PROJECT_CONTEXT.md`,
`docs/handoff/CURRENT_STATE.md`, `docs/handoff/ROADMAP.md`, and
`docs/handoff/PAYMENTS.md`. The first-session brief is `CLAUDE_CODE_PROMPT.md`.

## Architecture
Python 3.11+ (tested on 3.13.5), FastAPI/Uvicorn, SQLite, plain HTML/CSS/JavaScript.
No Node/npm frontend build is required. Entry point: `run.py`.
`server/app.py`: routes and workflows. `server/core.py`: storage, auth helpers,
validation. `server/seed.py`: fictional demo. `static/app.js` and `static/app.css`:
mobile UI. `static/api.js`: real API adapter. `static/demo.js`: separate demo adapter.
All source under `reference/` in the parent bundle is historical, not active.

## Commands (from this directory)
```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
python run.py --demo
```
Open `http://localhost:8000`. Use `python run.py` for a non-demo workspace.
For same-Wi-Fi sample testing only: `python run.py --demo --host 0.0.0.0`.

Browser checks are explicit, separate commands:
```sh
python -m pip install playwright==1.57.0
python -m playwright install chromium
python scripts/make_demo.py
python scripts/ui_regression.py
python scripts/mobile_layout_test.py
python scripts/ui_api_smoke.py
python scripts/live_http_smoke.py
```
`make_demo.py` writes `../kakiorder-demo.html`; browser reports go to `../previews/`.
The checked-in `demo.html` is not rebuilt by that command. Copy the generated file
there only as an explicit release step after verification.
`pytest.ini` prevents browser-script collection by ordinary pytest.
`live_http_smoke.py` starts its own `run.py` on a free port with temp data (real HTTP, not HTTPS).
Latest audit and plan: `docs/handoff/CLAUDE_SESSION_01.md`.

Phone preview (dev only): `KAKIORDER_DEVICE_FRAME=1 python run.py --demo` then open
`http://localhost:8000/dev/iphone-17?src=/order/dapur-kita` for an iPhone 17 device
frame (402x874pt, simulated safe areas). Use `src=/%23overview` for the owner view.
The flag lets the app be framed by its own origin; it is refused in production.
This is Chromium inside a drawn frame, not Safari: real-device checks still apply.

## Payment and safety invariants
- Payment is currently MANUAL. A screenshot, claim, redirect or timer is not payment
  proof. Never label an order provider-verified without authenticated confirmation.
- Keep manual_owner verification distinguishable from any future gateway evidence.
  Paid order value, provider settlement and bank deposit are separate concepts.
- Preserve server-side pricing, stock transactions, idempotency, tenant isolation,
  private receipt tokens, private payment images and status/feedback guards.
- Never make completed UI-only features that bypass the real backend.
- Never put credentials or customer details into source, browser bundles or fixtures.
- Do not delete/reset an existing database or rotate its `.secret` casually. Protect
  the complete `data/` folder. Test with synthetic/temp data, never real orders.
- `.env.example` is reference only: `run.py` does not load `.env` automatically.
- Never publish, push, spend money, run live payments or destructive migrations
  without explicit approval. Keep normal tool permissions; do not bypass them.

## Delivery discipline
Prefer small, testable changes. Keep production and demo contracts aligned.
Test at 320, 360, 390 and 430px first, then tablet/desktop. Include empty/error/loading
states, keyboard/focus, safe areas and checkout retries. Real iOS Safari and Android
Chrome validation remain necessary; Chromium emulation is not device certification.
Report commands actually run, failures, limitations and changed files. Do not weaken
assertions to get green tests. Update the relevant docs after implemented changes.
