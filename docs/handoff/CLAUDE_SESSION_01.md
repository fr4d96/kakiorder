# Claude Code session 01: baseline audit on macOS

Date: 22 November 2026 (Asia/Kuala_Lumpur). Scope: inspect, run and verify the
handed-over mobile-first app; fix only small blockers; plan the next work. No roadmap
feature was built, nothing was deployed, committed or pushed, and no paid service,
payment provider or real data was touched.

## 1. Summary

The handoff is sound. The backend suite, the three existing browser scripts and a
new real-network smoke test all pass on this Mac **after one small CSS fix**. That
fix was needed because, out of the box, `scripts/mobile_layout_test.py` failed on
macOS. Its fold check (first dish's Add button visible at 390x844) was only passing
on the handoff's Linux container, which renders the font stack with Arial. macOS
and iPhones render it with San Francisco, which is wider: the hero tagline wrapped
to 3 lines and pushed the button 13 px below the fold. The same root cause meant a
250-character merchant description (the API maximum) pushed the menu down by a
further ~127 px on any platform.

The most important *unfixed* findings are a platform-wide per-IP rate limit (H1),
the storefront showing no orderable dish above the fold on realistic phone heights
(M1), small/low-contrast text (M3) and the minified-style frontend source (M4).

## 2. Environment actually used

| Item | Value |
| --- | --- |
| Machine | macOS (Darwin 27.2.0), Apple silicon (arm64) |
| Python | 3.13.5 (python.org framework build), project venv at `kakiorder/.venv` |
| Packages | Exactly as pinned: fastapi 0.128.2, uvicorn 0.48.0, Pillow 12.3.0, qrcode 8.2, tzdata 2026.2, pytest 9.0.2, httpx 0.28.1 (+ starlette 0.50.0, pydantic 2.14.4 resolved) |
| Browser tests | Playwright 1.57.0 with its bundled Chromium headless shell 143.0.7499.4 |
| Not available | Physical iPhone/Android, Safari/WebKit, HTTPS host, payment provider |

The bundle was extracted so that the wrapper folder's contents sit in the session
folder (`KakiOrder/`), giving `KakiOrder/kakiorder/` (active app), `KakiOrder/previews/`,
`KakiOrder/kakiorder-demo.html` and `KakiOrder/reference/`. This is the layout the
scripts expect (`../previews`, `../kakiorder-demo.html`). The outer
`PACKAGE-MANIFEST.sha256` verified 122/122 files before any change. The folder is
**not a Git repository**; none was initialised (needs your approval).

## 3. Architecture (verified from code)

- `run.py`: argparse wrapper around `uvicorn.run('server.app:app')`. `--demo` sets
  `DEMO_MODE=1`. Proxy headers are trusted only for listed `TRUSTED_PROXY_IPS`.
  It does **not** load `.env`.
- `server/core.py` (~220 lines): data directory, `.secret` creation, SQLite schema
  (`init_db`, no migration framework), scrypt passwords, HMAC receipt tokens,
  stock query (`menu_items`), QR-order expiry (`expire_orders`), image re-encoding.
  Note: **importing it creates `KAKIORDER_DATA` (default `kakiorder/data/`) and
  `.secret`** as a side effect, so set `KAKIORDER_DATA` before import in any script.
- `server/app.py` (~730 lines): one FastAPI module with all routes. Security
  middleware (custom header + Origin check on writes, JSON-only, 5 MB cap, CSP and
  other headers), pydantic request models with `extra='forbid'`, cookie sessions
  (hashed tokens, 7 days), `BEGIN IMMEDIATE` transactions for checkout/stock/payment
  and status changes, idempotency table, audit log, analytics, CSV import/export.
- `static/app.js` (88 KB in 194 lines) + `static/app.css` (71 KB in 30 lines):
  single-page UI for owner and customer with hash routing; `static/api.js` is the
  real fetch adapter; `static/demo.js` is a separate in-browser reimplementation
  of the API for the standalone demo.
- Money is integer sen end to end; dates and cutoffs use `ZoneInfo('Asia/Kuala_Lumpur')`.

## 4. Exact Mac commands

From `KakiOrder/kakiorder`:

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m pip install playwright==1.57.0
python -m playwright install chromium
python scripts/make_demo.py
python scripts/ui_regression.py
python scripts/mobile_layout_test.py
python scripts/ui_api_smoke.py
python scripts/live_http_smoke.py
python run.py --demo
```

`python3` already resolves to 3.13.5 on this Mac. `CHROMIUM_PATH` is not needed:
when `chromium` is not on `PATH`, the scripts fall back to Playwright's own browser.
Run `make_demo.py` again after any change to `static/` before the demo-based scripts.

## 5. Results of this session (re-run, not copied)

| Check | Before fix | After fix |
| --- | --- | --- |
| `python -m pytest -q` | 28 passed | 28 passed (1 upstream DeprecationWarning from starlette's TestClient) |
| `scripts/make_demo.py` | OK | OK, writes `../kakiorder-demo.html` |
| `scripts/ui_regression.py` (demo) | 13 scenarios passed, 0 JS errors | 13 passed, 0 JS errors |
| `scripts/mobile_layout_test.py` (demo) | **FAILED** after the 80 width/screen checks: first Add button bottom at 857 px > 844 | 80 combinations + new long-description check + 320 px dialogs + 450 px height + tap targets passed, 0 JS errors |
| `scripts/ui_api_smoke.py` (in-process bridge) | Passed, 25 API calls, 0 JS errors | Passed, 25 calls, 0 JS errors |
| `scripts/live_http_smoke.py` (**new**, real HTTP) | n/a | 7 checks passed, 0 JS errors |
| Manual HTTP probes with curl | `/api/config` 200; POST without protection header 403; foreign Origin 403; `HEAD /` **405** | unchanged |

The "before" layout failure was reproduced twice. A scratch copy of that script
with only the fold assertion disabled showed that every later check passed, so the
fold check was the single failure.

## 6. What works, what is mocked, what is untested

**Verified working against the real backend (pytest, ui_api_smoke, live_http_smoke):**
registration/login/logout with server-side session revocation; HttpOnly + SameSite=Lax
cookie not readable by page JS; tenant isolation; add/publish dish; customer
`/order/<slug>` ordering from a separate cookie jar; server pricing; stock
concurrency; checkout idempotency; private receipt tokens; DuitNow claim leaves the
order `pending_review` (never paid); payment screenshot served only to the owner;
owner confirmation refused without `checked_merchant_statement`; verification
recorded as `manual_owner`; pickup collection record; fulfilment state rules;
feedback only after completion; CSV import/export safety; image validation.

**Verified only in the standalone demo (`static/demo.js`), not against the API:**
the 13 `ui_regression.py` scenarios (QR share sheet, edit/hide dish, CSV import UI,
copy/publish UI, prep list, search/categories, cart/draft retention, settings).
The backend counterparts of these rules are covered by pytest, but the
**production UI** for, e.g., CSV import, copy menu and the prep list has no
API-backed browser test.

**Mocked/simulated:** the demo's whole data layer; `ui_api_smoke.py`'s transport
(TestClient bridge); browser storage shims in the demo-based scripts.

**Untested:** real iOS Safari and Android Chrome; software keyboards; photo picker;
native share sheet / clipboard on the LAN preview (clipboard needs a secure context);
home-screen shortcut; HTTPS, `Secure` cookies and proxy headers; Docker build;
load; backup/restore; real wallet payment handoff.

**Needs merchant credentials or a product decision:** any automatic payment
confirmation (provider not chosen; see `PAYMENTS.md`), refunds, payout
reconciliation, public hosting/domain, messaging provider, rate-limit policy (H1),
storefront hero redesign (M1).

## 7. Findings, ordered by severity

**H1 (FIXED in the follow-up commit, see section 12). Rate limits were per client IP across the whole platform, not per business.**
`server/app.py` `rate_limit()` keys buckets by `(scope, ip)`: checkout 20/hour,
auth 12/15 min, payment claim 20/hour, feedback 40/hour. Reproduced: from one IP,
the 21st checkout returned 429 even though orders alternated between two different
businesses. Idempotent retries of an already-created order also consume budget,
because the limit runs before the idempotency lookup. Consequences: (a) behind a
reverse proxy without a correct `TRUSTED_PROXY_IPS`, every customer shares the
proxy's IP, so the *entire platform* is capped at 20 orders/hour. Production mode
does not require or warn about this. (b) Even when configured correctly, Malaysian
mobile carriers' shared (CGNAT) addresses and office Wi-Fi put many real customers
behind one IP, exactly the "office group ordering" use case. DEPLOYMENT.md mentions
shared networks but not the cross-business or proxy-wide effect.

**M1. On phones, the storefront shows no orderable dish without scrolling.** Measured
on the live server, after the fix, with San Francisco font metrics. First Add button
bottom: 320x568 -> 858 px, 360x640 -> 835, 390x664 (typical iPhone Safari visible
area) -> 839, 430x740 -> 898. Only the test's 390x844 viewport passes. The hero
(about 230 px), pickup card, section title, date rail, search and category chips all
come before the first dish. Fixing this means compacting the storefront hero, which
the docs ask to preserve unless a design change is requested, so it is left as a
product/design decision.

**M2 (fixed this session). A merchant description could push the menu down without
limit.** See section 8.

**M3. Small and low-contrast text.** A heuristic scan of the 8 demo screens at 390 px
found about 600 visible text elements under 12 px (including 8-9 px eyebrows and
the 9 px "Freshly made for pickup" badge). It also found 183 distinct text items
below WCAG AA contrast, mostly muted 10-11 px metadata at 3.2-4.3:1 (times, chart
labels, helper text). The scan approximates backgrounds; treat it as a pointer,
not an audit. It matters for owners reading phones in bright kitchens.

**M4. Frontend source is hard to maintain and review.** `static/app.js` is 88 KB on
194 lines and `static/app.css` is 71 KB on 30 lines (one line is about 9,900
characters). Diffs and code review will be close to unreadable, and merge conflicts
likely. There is no Git history, no CI and no linter. This is not an architecture
change: a one-time, behaviour-neutral reformat (no build step) would fix it, ideally
as its own commit right after a Git baseline.

**M5. Two implementations of the business rules.** `static/demo.js` re-implements
stock, payment and status rules in the browser for the standalone demo. The two most
detailed UI suites (`ui_regression.py`, `mobile_layout_test.py`) run only against
that demo. A production-UI regression can therefore pass the demo tests, and the
demo can drift from the API. Mitigation so far: `ui_api_smoke.py` and the new
`live_http_smoke.py`.

**L1. `HEAD /` returns 405.** Uptime monitors that use HEAD will report the site as down.

**L2. Owner work screens open with marketing-style headlines.** For example,
"Keep track of every ringgit." on Payments. At 390x844 the first payment card
starts below the fold.

**L3. The layout tests depend on the platform font.** The previous green result came
from Linux font fallback. Phone-layout assertions should be checked on macOS (and
ideally WebKit) as well.

**L4. Upstream test warning.** starlette's TestClient emits an anyio
`BlockingPortal` DeprecationWarning. It is harmless; do not upgrade pins silently.

Already documented and still true (not new): no refunds, payment ledger, payout
reconciliation, staff roles, password recovery, session/upload purge or schema
migrations; preferences grouped by dish name; pickup orders do not expire.

## 8. Changes made this session

| File | Change |
| --- | --- |
| `static/app.css` | Storefront hero tagline (`.shop-hero p`) clamped to 2 lines on phones/tablets and 3 at >=900 px, with `overflow-wrap:anywhere` for long unbroken words. CSS only. The full text stays in the DOM, so screen readers read all of it. |
| `scripts/mobile_layout_test.py` | Added a font-independent check: inject a 250-character description, then assert the tagline is at most 2 lines and the first Add button does not move. Verified it fails on the original CSS (163 px, 9 lines) and passes after the fix. No existing assertion was weakened. |
| `scripts/live_http_smoke.py` (new) | Starts `run.py` on a free port with temp non-demo data. Owner and customer use separate browser contexts. Covers registration and cookie flags, publish, `/order/<slug>` checkout, owner/customer separation, pickup fulfilment and feedback, the DuitNow claim -> pending_review -> owner-confirmed path with a private screenshot, and logout revocation. |
| `CLAUDE.md`, `README.md`, `docs/TESTING.md`, `docs/handoff/ACCEPTANCE_TESTS.md`, `CHANGELOG.md` | Added the new command and test notes. |
| `docs/handoff/CLAUDE_SESSION_01.md` | This record. |

Not changed: backend code, API, schema, payment behaviour, `demo.html` (release
snapshot), `.secret`/data. `MANIFEST.sha256` is the handoff's record and now
intentionally mismatches `static/app.css` and `scripts/mobile_layout_test.py`.
Regenerate it, or retire it in favour of Git, as you prefer.

## 9. Documentation vs implementation discrepancies

- `docs/TESTING.md` / handoff QA records the layout suite as passing. That result
  depended on Linux font fallback, and it failed on macOS until the fix above.
- `docs/DEPLOYMENT.md` presents `TRUSTED_PROXY_IPS` as needed only "if forwarded
  client IPs are needed". Because of H1, behind a proxy it is effectively required
  for the rate limits to work as intended.
- `docs/MOBILE-FIRST.md` notes that read-only metadata is intentionally small. The
  measured sizes go down to 8-9 px, below what that wording suggests.
- No other discrepancies were found in the payment, prep-list, expiry,
  analytics-definition or demo/production-separation claims I checked against code.

## 10. Phased plan with acceptance criteria

**Phase 0: development baseline (needs your approval for Git).**
1. `git init`; confirm `.gitignore` covers `data/`, `.venv/`, `.env`; first commit
   = exactly the current tree. *Accept:* `git status` clean; no data, secrets or venv tracked.
2. Behaviour-neutral reformat of `app.js` and `app.css` as its own commit (no build
   step introduced). *Accept:* all 5 scripts + pytest pass unchanged; the generated
   demo works; diff limited to whitespace and line breaks.
3. Optional CI (GitHub Actions or similar) running pytest plus the browser scripts.

**Phase 1: launch foundations.**
1. Rate-limit hardening (H1); see section 11.
2. Payment-attempt records separate from the order row (`PAYMENTS.md` boundary),
   keeping `manual_owner` as a labelled source. *Accept:* multiple claims/rejections
   per order keep full history; the existing paid-value numbers do not change.
3. Payment exception view (late payment to an expired/cancelled order, amount
   mismatch, duplicate reference). *Accept:* each case is visible with a resolution
   status; nothing is auto-marked paid.
4. Cancellation/refund *record* workflow (manual refunds recorded honestly, with
   no fake API success).
5. Account recovery, named staff with roles, session purge, backups with a tested
   restore, monitoring, privacy/retention operations; `HEAD /` support (L1).
6. Provider research and selection (CHIP, HitPay, Billplz candidates): current
   official docs, merchant eligibility, same-phone checkout, webhook signing,
   refunds, settlement reports. Sandbox-only adapter behind a provider-neutral
   interface. *No provider was researched or chosen in this session.*

**Phase 2: owner convenience.** Pickup slots with portion capacity (atomic);
reusable dish library with stable dish IDs (also fixes name-grouped analytics);
weekly planning; priced add-ons; walk-in/phone orders on shared stock; alerts.
Extend the existing prep list per slot rather than building another.

**Phase 3: reporting.** Reserved/confirmed/prepared/collected portions; service vs
payment vs payout dates; sell-through and leftovers; feedback with sample sizes;
contribution only when costs are supplied.

**Design track (decision needed):** a compact phone storefront hero so a dish is
visible at 390x664 (M1); a type-scale and contrast pass with a 12 px floor and
AA contrast for informative text (M3); task-first owner screen headers (L2).
*Accept:* first Add button visible at 360x640 and 390x664 with San Francisco
metrics; contrast scan clean for informative text; layout suite green.

## 11. Recommended next task (one, narrowly scoped)

**Rate-limit hardening (H1), after the Git baseline.**
1. Key checkout, claim and feedback limits by `(scope, business, ip)`.
2. Skip counting an idempotent replay of an already-created order.
3. Make the limits named constants.
4. Log a clear startup warning in production mode when `TRUSTED_PROXY_IPS` is
   empty, and correct DEPLOYMENT.md.

*Acceptance:* new pytest cases show that 20 orders to business A do not block
business B, that a replayed idempotency key never returns 429 or creates a second
order, and that the existing 28 tests plus all browser scripts still pass. Exact
limit values stay as they are unless you decide otherwise: that is a product/abuse
policy choice.

## 12. Follow-up in the same session: H1 fixed

Implemented the recommended task. In `server/app.py`:

- Limits are named in `RATE_LIMITS`. Values are unchanged (a policy decision for
  you): checkout 20/h, claim 20/h, feedback 40/h, auth 12/15 min, upload 30/h,
  demo 30/min.
- Buckets are keyed `(scope, partition, ip)`. Checkout is partitioned by business,
  and upload by the owner's business. Claim/feedback use the business of a validly
  signed receipt token (`token_business`); invalid tokens share one per-IP bucket,
  so guessing stays limited. Auth stays platform-wide per IP (no business context
  at sign-in).
- Checkout resolves the store and checks the idempotency key *before* the limit.
  A replay of an existing order returns it without counting. The original
  in-transaction re-check is kept for concurrent retries.
- `proxy_warning()` logs a startup warning when `KAKIORDER_ENV=production` and
  `TRUSTED_PROXY_IPS` is empty (verified by starting `run.py` both ways).
- 4 new pytest cases; all failed before the change and pass after. Suite: 32 passed.
  ui_regression, mobile_layout_test, ui_api_smoke and live_http_smoke re-run green.
- DEPLOYMENT.md updated: `TRUSTED_PROXY_IPS` is required behind a proxy, and the
  limits are listed.

Still open: auth (12/15 min per IP) can still affect many owners behind one carrier
NAT. Limits remain process-local (single instance only). Shared-store limiting,
bot mitigation and limit values need a product/ops decision.
