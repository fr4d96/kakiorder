# Acceptance and regression checklist

## Existing automated baseline

From the project folder with the virtual environment active:

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m pip install playwright==1.57.0
python -m playwright install chromium
python scripts/make_demo.py
python scripts/ui_regression.py
python scripts/mobile_layout_test.py
python scripts/ui_api_smoke.py
python scripts/live_http_smoke.py
```

Do not run the browser scripts by importing them into pytest. `pytest.ini` selects
the backend suite. The browser commands run separately and require their browser
binary. `CHROMIUM_PATH` can select an installed Chromium executable.

The demo builder writes outside the project to `../kakiorder-demo.html`. Browser
screenshots/reports go to `../previews/`. The builder uses synthetic temporary data.
The checked-in `demo.html` is not the browser tests' input unless explicitly copied.

## Owner mobile acceptance

At 320, 360, 390 and 430px: navigate all five bottom tabs; publish/edit/copy/import a
menu; add a photo; change stock/availability; review an order/payment reference;
prepare/mark ready/collect/complete; inspect prep totals; view feedback; share a
menu link; save settings. Controls must remain accessible without horizontal page
scrolling, including an open sheet and a short viewport.

## Customer mobile acceptance

Search/filter dishes; increase/decrease quantities; handle sold-out/changed prices;
open cart/checkout; retain entered details when returning to the cart; validate
name/phone/required fields; retry a submission safely; obtain a private receipt;
submit payment evidence; see truthful pending/verified states; give eligible feedback.

## Backend invariants

Preserve price authority, last-portion concurrency, checkout idempotency, auth and
business isolation, private tokens/images, payment-reference uniqueness, valid
status transitions, feedback eligibility, reservation rules, CSV safety and upload
validation. Add focused tests when changing any of these paths.

## Real-device manual checks still required

Test current Safari on an actual iPhone and Chrome on an actual Android phone.
Check safe areas, software keyboard, browser Back, focus, scrolling, image selection,
sharing/copy permissions, home-screen shortcut, weak/interrupted connections, and
the selected wallet's actual same-device payment handoff. Test zoom/readability and
assistive technology. Chromium emulation alone is insufficient evidence.

## Integration and production boundaries

The current API smoke uses a browser-to-TestClient bridge and a temporary SQLite
database. Add actual HTTP/browser session checks before launch. A local HTTP pass
is not certification of TLS, proxy headers, cookie policy, live provider webhooks,
production performance, privacy compliance or accessibility.

Do not run destructive tests against a merchant's real data. Do not perform live
charges/refunds without approval and a documented safe test plan.
