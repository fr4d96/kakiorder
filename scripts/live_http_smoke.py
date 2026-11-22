"""Real-network smoke test: a real uvicorn process, real HTTP, real browser cookies.

Unlike ui_api_smoke.py (which bridges fetch into an in-process TestClient), this
starts `run.py` on a free localhost port with a temporary, synthetic data
directory and drives the production UI from two separate browser contexts:
an owner and a customer, each with its own cookie jar, as on two phones.

What it proves: the production HTML/JS loads from the server, the customer
ordering URL /order/<slug> works, session cookies are HttpOnly/SameSite=Lax and
scoped to the owner context, and both payment paths keep truthful states over HTTP.
What it does NOT prove: HTTPS, Secure cookies, reverse-proxy headers, a public
deployment, real wallet/QR handoff, or any automatic payment confirmation.

Run from the project directory:  python scripts/live_http_smoke.py
"""
import base64, io, json, os, shutil, socket, subprocess, sys, tempfile, time, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT.parent / 'previews'
OUT.mkdir(exist_ok=True)
H = {'X-Kakiorder-Request': '1'}
# New kitchens pre-order: a date closes the day before at 20:00, so the menu two days ahead
# is always still open, whatever time this runs.
SERVICE_DAY = (datetime.now(ZoneInfo('Asia/Kuala_Lumpur')).date() + timedelta(days=2)).isoformat()


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def png_data_url(color):
    buf = io.BytesIO()
    Image.new('RGB', (120, 120), color).save(buf, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()


def main():
    tmp = tempfile.TemporaryDirectory(prefix='kakiorder-live-http-')
    port = free_port()
    base = f'http://127.0.0.1:{port}'
    env = {k: v for k, v in os.environ.items() if k not in ('PUBLIC_BASE_URL', 'KAKIORDER_ENV', 'TRUSTED_PROXY_IPS')}
    env.update(KAKIORDER_DATA=tmp.name, DEMO_MODE='0')
    server = subprocess.Popen([sys.executable, 'run.py', '--port', str(port)], cwd=ROOT, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    checks = []

    def passed(text):
        checks.append(text)
        print('PASS:', text)

    def open_checkout(page, base, slug, errors):
        """A returning visit in a fresh tab: add one dish and open checkout."""
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(f'{base}/order/{slug}')
        page.get_by_role('button', name='Add Nasi Lemak Live to order', exact=True).click()
        page.get_by_role('button', name='View your order', exact=True).click()
        page.get_by_role('button', name='Continue to checkout', exact=True).click()

    def clear_cart(page):
        # Carts are shared by all tabs of the site; empty this probe's cart so later totals stay exact.
        page.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('kakiorder-cart:')).forEach(k=>localStorage.removeItem(k))")

    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(base + '/api/config', timeout=1)
                break
            except OSError:
                if server.poll() is not None:
                    raise RuntimeError('Server exited early:\n' + server.stdout.read())
                time.sleep(0.1)
        else:
            raise RuntimeError('Server did not start within 10 seconds.')
        assert json.loads(urllib.request.urlopen(base + '/api/config').read())['demo_enabled'] is False
        passed(f'uvicorn serves the app over real HTTP on {base} (demo disabled, temp data)')

        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'), headless=True)
            phone = dict(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
            owner_ctx, customer_ctx = browser.new_context(**phone), browser.new_context(**phone)
            owner, customer = owner_ctx.new_page(), customer_ctx.new_page()
            errors = []
            for pg in (owner, customer):
                pg.set_default_timeout(8000)
                pg.on('pageerror', lambda e: errors.append(str(e)))

            # Owner registers through the real UI.
            owner.goto(base + '/')
            owner.get_by_role('button', name='Create a business', exact=True).click()
            owner.get_by_label('Your name', exact=True).fill('Live Owner')
            owner.get_by_label('Business name', exact=True).fill('Live HTTP Kitchen')
            owner.get_by_label('Email address', exact=True).fill('owner@live-http.test')
            owner.get_by_label('Password', exact=True).fill('test-only-long-password-2026')
            owner.get_by_role('button', name='Create my kitchen', exact=True).click()
            owner.wait_for_selector('.home-metrics')
            cookie = next(c for c in owner_ctx.cookies() if c['name'] == 'ko_session')
            assert cookie['httpOnly'] and cookie['sameSite'] == 'Lax', cookie
            assert not customer_ctx.cookies(), 'customer context must not share the owner session'
            assert owner.evaluate("document.cookie.includes('ko_session')") is False
            passed('Registration sets an HttpOnly, SameSite=Lax session cookie invisible to page JS')

            # Owner adds and publishes a dish through the real UI.
            owner.locator('.bottom-nav').get_by_role('link', name='Menu', exact=True).click()
            owner.get_by_label('Dashboard menu date', exact=True).fill(SERVICE_DAY)
            expect(owner.get_by_text('Orders close', exact=False)).to_contain_text('8:00 pm')  # day-before default
            owner.get_by_role('button', name='Add a dish', exact=True).click()
            owner.get_by_label('Dish name', exact=True).fill('Nasi Lemak Live')
            owner.get_by_label('Price (RM)', exact=True).fill('12.90')
            owner.get_by_label('Total portions for this day', exact=True).fill('10')
            owner.get_by_role('button', name='Add to menu', exact=True).click()
            owner.get_by_role('button', name='Publish menu', exact=True).click()
            expect(owner.get_by_role('button', name='Unpublish', exact=True)).to_be_visible()
            state = owner.request.get(base + '/api/owner/state?date=' + SERVICE_DAY, headers=H).json()
            slug, day = state['business']['slug'], state['date']
            assert state['menu']['cutoff_days_before'] == 1 and state['menu']['cutoff'] == '20:00'
            item_id = state['menu']['items'][0]['id']
            assert state['share_url'] == f'{base}/order/{slug}', state['share_url']
            passed('Owner adds and publishes a dish; share link points at the live /order/<slug> URL')

            # Customer opens the real ordering URL in a separate cookie jar and checks out. Today has no
            # menu, so the plain link must open on the next menu still taking orders.
            customer.goto(f'{base}/order/{slug}')
            expect(customer.get_by_role('heading', name='Menu for', exact=False)).to_be_visible()
            service_label = 'Menu for ' + datetime.fromisoformat(SERVICE_DAY).strftime('%a, %-d %b')  # e.g. Menu for Tue, 24 Nov
            expect(customer.locator('.shop-section-title')).to_contain_text(service_label)
            assert customer.get_by_role('searchbox').count() == 0 and customer.locator('.shop-main input[type=date]').count() == 0
            customer.get_by_role('button', name='Add Nasi Lemak Live to order', exact=True).click()
            customer.get_by_role('button', name='View your order', exact=True).click()
            customer.get_by_role('button', name='Continue to checkout', exact=True).click()
            customer.get_by_label('Your name', exact=True).fill('Live Customer')
            customer.get_by_label('Mobile number', exact=True).fill('0123456789')
            customer.locator('input[name=privacy]').check()
            customer.get_by_role('button', name='Place order', exact=False).click()
            customer.wait_for_selector('.receipt-main')
            expect(customer.get_by_text('RM 12.90 to pay at pickup.', exact=True)).to_be_visible()
            expect(customer.get_by_role('heading', name='Order confirmed!', exact=True)).to_be_visible()
            expect(customer.get_by_text('Thank you for ordering, Live.', exact=True)).to_be_visible()
            expect(customer.locator('.receipt-when')).to_contain_text('11:00 am')
            expect(customer.locator('.receipt-when')).to_contain_text('1:00 pm')
            assert customer.locator('.steps').count() == 0  # no step tracker on the simplified receipt
            token = customer.evaluate('decodeURIComponent(location.hash.slice(9))')
            assert customer.request.get(base + '/api/owner/state', headers=H).status == 401
            # Coming back later in a fresh tab (sessionStorage is per tab): the link must still be there.
            later = customer_ctx.new_page()
            later.on('pageerror', lambda e: errors.append(str(e)))
            later.goto(f'{base}/order/{slug}')
            track = later.get_by_role('link', name='Track your latest order', exact=False)
            expect(track).to_contain_text('For ')
            track.click()
            later.wait_for_selector('.receipt-main')
            expect(later.get_by_text('Nasi Lemak Live', exact=False).first).to_be_visible()
            later.close()
            # Remember me: the next visit is pre-filled from this phone; "Not you?" removes it.
            again = customer_ctx.new_page()
            open_checkout(again, base, slug, errors)
            expect(again.get_by_text('Welcome back,', exact=False)).to_be_visible()
            expect(again.get_by_label('Your name', exact=True)).to_have_value('Live Customer')
            expect(again.get_by_label('Mobile number', exact=True)).to_have_value('0123456789')
            again.get_by_role('button', name='Not you?', exact=True).click()
            expect(again.get_by_label('Your name', exact=True)).to_have_value('')
            expect(again.get_by_label('Mobile number', exact=True)).to_have_value('')
            assert again.evaluate(f"localStorage.getItem('kakiorder-details:{slug}')") is None
            clear_cart(again)
            again.close()
            passed('Remember me: a returning visit is pre-filled from this phone; "Not you?" clears it')
            passed('Customer link opens on the next open pre-order menu; orders over HTTP; cannot read owner data')

            # Owner fulfils the pickup order through the real UI.
            owner.evaluate('location.hash="orders"')
            owner.get_by_role('button', name='Start preparing', exact=True).click()
            owner.get_by_role('button', name='Mark ready', exact=True).click()
            owner.get_by_role('button', name='Review payment', exact=True).click()
            owner.get_by_label('Verified transaction / collection reference', exact=True).fill('LIVE-PICKUP-001')
            owner.locator('input[name=checked_merchant_statement]').check()
            owner.get_by_role('button', name='Save payment review', exact=True).click()
            owner.get_by_role('button', name='Complete order', exact=True).click()
            expect(owner.locator('.tag.completed')).to_be_visible()
            customer.reload()
            customer.get_by_label('Loved it', exact=True).check()
            customer.get_by_role('button', name='Send feedback', exact=True).click()
            expect(customer.get_by_role('button', name='Update feedback', exact=True)).to_be_visible()
            receipt = customer.request.get(base + '/api/public/receipt', headers={**H, 'X-Order-Token': token}).json()['order']
            assert receipt['status'] == 'completed' and receipt['payment_status'] == 'paid'
            assert receipt['verification_source'] == 'manual_owner' and 'verified_reference' not in receipt
            passed('Pickup order: prepare, ready, manual collection record, complete, feedback - over HTTP')

            # DuitNow QR path over real HTTP: a claim must never mark the order paid by itself.
            qr = owner.request.post(base + '/api/owner/image', headers=H, data={'data': png_data_url('#204f3b')})
            assert qr.ok, qr.text()
            biz = state['business']
            settings = {k: biz[k] for k in ('name', 'description', 'address', 'pickup_info')}
            settings.update(merchant_name='LIVE HTTP KITCHEN SDN BHD', payment_qr=qr.json()['image'],
                            accepting_orders=True, allow_pickup_payment=True)
            assert owner.request.put(base + '/api/owner/settings', headers=H, data=settings).ok
            order = customer.request.post(f'{base}/api/public/store/{slug}/orders',
                                          headers={**H, 'Idempotency-Key': 'live-http-smoke-qr-0001'},
                                          data={'date': day, 'customer_name': 'QR Customer', 'phone': '0123456789',
                                                'notes': '', 'payment_method': 'duitnow',
                                                'items': [{'item_id': item_id, 'quantity': 2}]})
            assert order.ok, order.text()
            qr_token, qr_id = order.json()['token'], order.json()['id']
            ch = {**H, 'X-Order-Token': qr_token}
            r = customer.request.get(base + '/api/public/receipt', headers=ch).json()['order']
            assert r['payment_status'] == 'unpaid' and r['amount_sen'] == 2580 and r['merchant_name_snapshot'] == 'LIVE HTTP KITCHEN SDN BHD'
            # Unpaid QR order: thank the customer but do not call it confirmed (it expires if unpaid).
            customer.goto(f'{base}/order/{slug}#receipt={qr_token}')
            expect(customer.get_by_role('heading', name='Thank you for ordering, QR!', exact=True)).to_be_visible()
            expect(customer.get_by_text('Complete your payment below to confirm your order.', exact=True)).to_be_visible()
            assert customer.get_by_role('heading', name='Order confirmed!').count() == 0
            claim = customer.request.post(base + '/api/public/payment-claim', headers=ch,
                                          data={'reference': 'CUSTOMER-REF-123', 'receipt': png_data_url('#ffffff')})
            assert claim.ok, claim.text()
            r = customer.request.get(base + '/api/public/receipt', headers=ch).json()['order']
            assert r['payment_status'] == 'pending_review' and r['has_receipt'] and not r['paid_at']
            customer.reload()
            expect(customer.get_by_text('The kitchen is checking your payment.', exact=False)).to_be_visible()
            assert customer.request.get(f'{base}/api/owner/orders/{qr_id}/receipt-image').status == 401
            assert owner.request.get(f'{base}/api/owner/orders/{qr_id}/receipt-image').ok
            blocked = owner.request.post(f'{base}/api/owner/orders/{qr_id}/payment', headers=H,
                                         data={'decision': 'confirm', 'reference': 'BANK-REF-9001', 'note': '',
                                               'checked_merchant_statement': False})
            assert blocked.status == 400, blocked.text()
            ok = owner.request.post(f'{base}/api/owner/orders/{qr_id}/payment', headers=H,
                                    data={'decision': 'confirm', 'reference': 'BANK-REF-9001', 'note': '',
                                          'checked_merchant_statement': True})
            assert ok.ok, ok.text()
            r = customer.request.get(base + '/api/public/receipt', headers=ch).json()['order']
            assert r['payment_status'] == 'paid' and r['verification_source'] == 'manual_owner'
            passed('QR path: unpaid -> claim is pending_review only; screenshot owner-only; paid needs statement check')

            # Delivery: the owner switches it on in Settings; the customer must give an address.
            owner.evaluate('location.hash="settings"')
            owner.locator('input[name=allow_delivery]').check()
            owner.get_by_label('Delivery details for customers', exact=True).fill('Free delivery to selected areas in Teluk Intan.')
            owner.get_by_role('button', name='Save kitchen settings', exact=True).click()
            expect(owner.get_by_text('Kitchen settings saved.', exact=False)).to_be_visible()
            assert owner.request.get(base + '/api/owner/state', headers=H).json()['business']['allow_delivery']
            customer.goto(f'{base}/order/{slug}')
            expect(customer.get_by_text('Pickup or delivery', exact=True).first).to_be_visible()
            customer.get_by_role('button', name='Add Nasi Lemak Live to order', exact=True).click()
            customer.get_by_role('button', name='View your order', exact=True).click()
            customer.get_by_role('button', name='Continue to checkout', exact=True).click()
            customer.get_by_label('Your name', exact=True).fill('Delivery Customer')
            customer.get_by_label('Mobile number', exact=True).fill('0123456789')
            expect(customer.locator('#f-delivery')).to_be_hidden()  # pickup is the default
            customer.locator('input[name=fulfilment][value=delivery]').check()
            expect(customer.get_by_label('Delivery address', exact=True)).to_be_visible()
            customer.locator('input[name=payment_method][value=pickup]').check()
            customer.locator('input[name=privacy]').check()
            customer.get_by_role('button', name='Place order', exact=False).click()
            expect(customer.get_by_text('Enter your full delivery address', exact=False).first).to_be_visible()
            assert customer.locator('.receipt-main').count() == 0, 'order must not be placed without an address'
            address = 'No. 12, Jalan Merdeka, Taman Sentosa, Teluk Intan'
            customer.get_by_label('Delivery address', exact=True).fill(address)
            customer.get_by_role('button', name='Place order', exact=False).click()
            customer.wait_for_selector('.receipt-main')
            expect(customer.get_by_text('DELIVERY TO', exact=True)).to_be_visible()
            expect(customer.get_by_text(address, exact=True)).to_be_visible()
            expect(customer.get_by_text('RM 12.90 to pay on delivery.', exact=True)).to_be_visible()
            owner.evaluate('location.hash="overview"')
            owner.evaluate('location.hash="orders"')
            expect(owner.locator('.order-address', has_text=address)).to_be_visible()
            passed('Delivery: owner enables it; checkout requires an address; receipt and order card show it')
            back = customer_ctx.new_page()
            open_checkout(back, base, slug, errors)
            expect(back.get_by_label('Your name', exact=True)).to_have_value('Delivery Customer')
            expect(back.locator('input[name=fulfilment][value=delivery]')).to_be_checked()
            expect(back.get_by_label('Delivery address', exact=True)).to_have_value(address)
            clear_cart(back)
            back.close()
            passed('Remember me keeps delivery and the address for the next order on this phone')

            # Logout really revokes the server session, not only the browser cookie.
            stolen = next(c for c in owner_ctx.cookies() if c['name'] == 'ko_session')
            assert owner.request.post(base + '/api/auth/logout', headers=H, data={}).ok
            replay = urllib.request.Request(base + '/api/owner/state', headers={'Cookie': 'ko_session=' + stolen['value']})
            try:
                urllib.request.urlopen(replay)
                raise AssertionError('revoked session still worked')
            except urllib.error.HTTPError as e:
                assert e.code == 401
            passed('Logout revokes the session server-side; a replayed cookie gets 401')

            assert not errors, errors
            customer.screenshot(path=str(OUT / 'live-http-receipt-390.png'))
            browser.close()
        (OUT / 'live-http-report.json').write_text(json.dumps({
            'result': 'PASS', 'checks': checks, 'transport': 'real HTTP to a local uvicorn process; not HTTPS, not a deployment'}, indent=2))
        print(f'RESULT: {len(checks)} live HTTP checks passed, zero JavaScript errors')
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
        tmp.cleanup()


if __name__ == '__main__':
    main()
