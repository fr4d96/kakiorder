"""Executable regression suite for ordering, privacy, stock and payment invariants."""
import base64
import csv
import io
import os
import secrets
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
_TEST_DIR=tempfile.TemporaryDirectory(prefix='kakiorder-tests-')
os.environ['KAKIORDER_DATA']=_TEST_DIR.name
os.environ['DEMO_MODE']='0'
os.environ.pop('KAKIORDER_ENV',None)
os.environ.pop('PUBLIC_BASE_URL',None)
from server.app import app, RATE_BUCKETS
from server.core import today, now, connection

H={'X-Kakiorder-Request':'1'}
DAY=today()
PASSWORD='a-long-test-password-123'

@pytest.fixture(autouse=True)
def clear_limits():
    RATE_BUCKETS.clear()


def client():
    return TestClient(app,headers=H)


def business():
    c=client()
    suffix=secrets.token_hex(6)
    body={'email':suffix+'@example.test','password':PASSWORD,'owner_name':'Test Owner','name':'Test Kitchen', 'slug':'test-'+suffix}
    r=c.post('/api/auth/register',json=body)
    assert r.status_code==200,r.text
    return c,r.json()['business']


def dish(c,day=DAY,stock=10,price=1290,name='Nasi Lemak'):
    body={'date':day,'name':name,'description':'A test dish','category':'Mains','price_sen':price,'stock':stock,'available':True,'image':'/assets/food-nasi.svg'}
    r=c.post('/api/owner/items',json=body)
    assert r.status_code==200,r.text
    return r.json()['id'],body


def publish(c,day=DAY):
    # Same-day ordering until 23:59, so a menu published for today is open in these tests.
    # (New kitchens default to the pre-order model: the day before at 20:00.)
    r=c.put('/api/owner/menu',json={'date':day,'published':True,'cutoff':'23:59','cutoff_days_before':0})
    assert r.status_code==200,r.text


def checkout(c,b,iid,quantity=1,method='pickup',key=None,day=DAY,name='Test Customer'):
    return c.post('/api/public/store/'+b['slug']+'/orders',headers={'Idempotency-Key':key or secrets.token_hex(16)},json={
        'date':day,'customer_name':name,'phone':'0123456789','notes':'Test notes',
        'payment_method':method,'items':[{'item_id':iid,'quantity':quantity}]})


def placed(c,b,iid,**kwargs):
    r=checkout(c,b,iid,**kwargs)
    assert r.status_code==200,r.text
    return r.json()


def get_receipt(c,token):
    r=c.get('/api/public/receipt',headers={'X-Order-Token':token})
    assert r.status_code==200,r.text
    return r.json()['order']


def confirm(c,oid,reference=None):
    return c.post(f'/api/owner/orders/{oid}/payment',json={'decision':'confirm','reference':reference or 'TX-'+secrets.token_hex(8),'checked_merchant_statement':True,'note':''})


def png_data(width=40,height=40):
    stream=io.BytesIO()
    Image.new('RGB',(width,height),'white').save(stream,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(stream.getvalue()).decode()


def set_qr(c):
    result=c.post('/api/owner/image',json={'data':png_data()})
    assert result.status_code==200,result.text
    path=result.json()['image']
    b=c.get('/api/owner/state').json()['business']
    body={k:b[k] for k in ['name','description','address','pickup_info','merchant_name','payment_qr','accepting_orders','allow_pickup_payment']}
    body.update(payment_qr=path,merchant_name='TEST ONLY - NO PAYMENT')
    r=c.put('/api/owner/settings',json=body)
    assert r.status_code==200,r.text
    return path


def complete(c,oid):
    assert confirm(c,oid).status_code==200
    for state in ['preparing','ready','completed']:
        r=c.post(f'/api/owner/orders/{oid}/status',json={'status':state})
        assert r.status_code==200,r.text


def test_registration_session_and_private_owner_access():
    c,b=business()
    state=c.get('/api/owner/state').json()
    assert state['business']['id']==b['id']
    assert 'password_hash' not in str(state)
    assert client().get('/api/owner/state').status_code==401
    c.post('/api/auth/logout',json={})
    assert c.get('/api/owner/state').status_code==401


def test_login_password_and_case_insensitive_email():
    c,b=business()
    other=client()
    assert other.post('/api/auth/login',json={'email':b['email'],'password':'wrong'}).status_code==401
    r=other.post('/api/auth/login',json={'email':b['email'].upper(),'password':PASSWORD})
    assert r.status_code==200
    assert 'HttpOnly' in r.headers['set-cookie'] and 'SameSite=lax' in r.headers['set-cookie']


def test_csrf_header_and_cross_origin_are_blocked():
    c,b=business()
    assert TestClient(app).post('/api/auth/logout',json={}).status_code==403
    assert c.post('/api/auth/logout',json={},headers={'Origin':'https://untrusted.example'}).status_code==403
    assert c.get('/api/owner/state').status_code==200


def test_draft_hidden_publish_visible_and_hidden_item_not_orderable():
    c,b=business();iid,body=dish(c)
    assert c.get('/api/public/store/'+b['slug']+'?date='+DAY).json()['items']==[]
    publish(c)
    result=c.get('/api/public/store/'+b['slug']+'?date='+DAY).json()
    assert len(result['items'])==1 and result['can_order']
    assert 'email' not in result['business']
    c.put('/api/owner/items/'+iid,json={**body,'available':False})
    assert c.get('/api/public/store/'+b['slug']+'?date='+DAY).json()['items']==[]
    assert checkout(c,b,iid).status_code==409


def test_cannot_publish_empty_menu_or_edit_past_day():
    c,b=business()
    assert c.put('/api/owner/menu',json={'date':DAY,'published':True}).status_code==400
    past=(now().date()-timedelta(days=1)).isoformat()
    assert c.post('/api/owner/items',json={'date':past,'name':'Rice','price_sen':100,'stock':2}).status_code==400


def test_server_prices_and_quantity_validation():
    c,b=business();iid,body=dish(c,price=1290);publish(c)
    result=placed(c,b,iid,quantity=2)
    assert get_receipt(c,result['token'])['amount_sen']==2580
    for quantity in [-1,0,31,1.2,True]:
        assert checkout(c,b,iid,quantity=quantity).status_code==422
    bad={'date':DAY,'customer_name':'Customer','phone':'0123456789','payment_method':'pickup','items':[{'item_id':iid,'quantity':1}],'amount_sen':1}
    assert c.post('/api/public/store/'+b['slug']+'/orders',json=bad,headers={'Idempotency-Key':secrets.token_hex(16)}).status_code==422


def test_stock_limit_and_atomic_concurrent_reservations():
    c,b=business();iid,body=dish(c,stock=3);publish(c)
    def buy(_):
        return checkout(client(),b,iid).status_code
    with ThreadPoolExecutor(max_workers=6) as pool:
        codes=list(pool.map(buy,range(6)))
    assert codes.count(200)==3 and codes.count(409)==3,codes
    assert c.get('/api/owner/state').json()['menu']['items'][0]['ordered']==3


def test_idempotent_checkout_does_not_duplicate_or_change_payload():
    c,b=business();iid,body=dish(c);publish(c)
    key=secrets.token_hex(16)
    first=placed(c,b,iid,key=key)
    repeat=placed(c,b,iid,key=key)
    assert first==repeat
    assert c.get('/api/owner/state').json()['analytics']['summary']['portions']==1
    assert checkout(c,b,iid,quantity=2,key=key).status_code==409


def test_price_snapshot_and_stock_cannot_drop_below_reserved():
    c,b=business();iid,body=dish(c,stock=5);publish(c)
    result=placed(c,b,iid,quantity=2)
    assert c.put('/api/owner/items/'+iid,json={**body,'stock':1}).status_code==409
    assert c.put('/api/owner/items/'+iid,json={**body,'price_sen':2200}).status_code==200
    old=get_receipt(c,result['token'])
    assert old['amount_sen']==2580 and old['items'][0]['unit_sen']==1290
    new=placed(c,b,iid)
    assert get_receipt(c,new['token'])['amount_sen']==2200


def test_cancellation_releases_stock_and_excludes_analytics():
    c,b=business();iid,_=dish(c,stock=2);publish(c)
    order=placed(c,b,iid,quantity=2)
    assert checkout(c,b,iid).status_code==409
    assert c.post('/api/owner/orders/'+order['id']+'/status',json={'status':'cancelled'}).status_code==200
    data=c.get('/api/owner/state').json()
    assert data['analytics']['summary']['portions']==0 and data['menu']['items'][0]['ordered']==0
    assert checkout(c,b,iid,quantity=2).status_code==200


def test_tenants_cannot_read_or_modify_each_other():
    a,ba=business();ia,body=dish(a);publish(a);o=placed(a,ba,ia)
    b,bb=business()
    assert b.put('/api/owner/items/'+ia,json=body).status_code==404
    assert b.post('/api/owner/orders/'+o['id']+'/status',json={'status':'preparing'}).status_code==404
    assert confirm(b,o['id']).status_code==404
    assert b.get('/api/owner/orders/'+o['id']+'/receipt-image').status_code==404
    assert b.get('/api/owner/state').json()['orders']==[]
    assert 'Test Customer' not in b.get('/api/owner/export').text


def test_receipt_is_protected_by_unpredictable_token():
    c,b=business();iid,_=dish(c);publish(c);o=placed(c,b,iid)
    assert client().get('/api/public/receipt').status_code==404
    assert client().get('/api/public/receipt',headers={'X-Order-Token':o['token'][:-1]+'z'}).status_code==404
    assert get_receipt(client(),o['token'])['id']==o['id']
    assert 'token' not in c.get('/api/owner/state').json()['orders'][0]


def test_qr_requires_configuration_and_pins_merchant_details():
    c,b=business();iid,_=dish(c);publish(c)
    assert checkout(c,b,iid,method='duitnow').status_code==409
    path=set_qr(c)
    o=placed(c,b,iid,method='duitnow')
    r=get_receipt(c,o['token'])
    assert r['payment_qr_snapshot']==path and r['merchant_name_snapshot']=='TEST ONLY - NO PAYMENT'
    assert r['expires_at']


def test_customer_claim_never_marks_paid_and_screenshot_is_private():
    c,b=business();iid,_=dish(c);publish(c);set_qr(c);o=placed(c,b,iid,method='duitnow')
    r=client().post('/api/public/payment-claim',headers={'X-Order-Token':o['token']},json={'reference':'CUSTOMER-CLAIM','receipt':png_data()})
    assert r.status_code==200,r.text
    assert get_receipt(c,o['token'])['payment_status']=='pending_review'
    assert c.get('/api/owner/state').json()['analytics']['summary']['paid_sen']==0
    assert c.get('/api/owner/orders/'+o['id']+'/receipt-image').status_code==200
    assert client().get('/api/owner/orders/'+o['id']+'/receipt-image').status_code==401
    assert c.post('/api/owner/orders/'+o['id']+'/payment',json={'decision':'confirm','reference':'BANK-TX'}).status_code==400
    assert confirm(c,o['id'],'BANK-TX').status_code==200
    assert get_receipt(c,o['token'])['payment_status']=='paid'


def test_verified_reference_cannot_be_reused_and_paid_orders_cannot_cancel():
    c,b=business();iid,_=dish(c);publish(c)
    a=placed(c,b,iid);d=placed(c,b,iid)
    assert confirm(c,a['id'],'UNIQUE-TX-1').status_code==200
    assert confirm(c,d['id'],'unique-tx-1').status_code==409
    assert c.post('/api/owner/orders/'+a['id']+'/status',json={'status':'cancelled'}).status_code==409


def test_unpaid_qr_cannot_prepare_and_unpaid_pickup_cannot_complete():
    c,b=business();iid,_=dish(c);publish(c);set_qr(c)
    qr=placed(c,b,iid,method='duitnow');pickup=placed(c,b,iid)
    assert c.post('/api/owner/orders/'+qr['id']+'/status',json={'status':'preparing'}).status_code==409
    for status in ['preparing','ready']:
        assert c.post('/api/owner/orders/'+pickup['id']+'/status',json={'status':status}).status_code==200
    assert c.post('/api/owner/orders/'+pickup['id']+'/status',json={'status':'completed'}).status_code==409
    assert confirm(c,pickup['id']).status_code==200
    assert c.post('/api/owner/orders/'+pickup['id']+'/status',json={'status':'completed'}).status_code==200


def test_feedback_only_for_purchased_dishes_after_completion_and_upserts():
    c,b=business();iid,_=dish(c);other,_=dish(c,name='Another dish');publish(c);o=placed(c,b,iid)
    h={'X-Order-Token':o['token']}
    body={'item_id':iid,'choice':'like','comment':'Loved it'}
    assert c.post('/api/public/feedback',headers=h,json=body).status_code==409
    complete(c,o['id'])
    assert c.post('/api/public/feedback',headers=h,json={**body,'item_id':other}).status_code==403
    assert c.post('/api/public/feedback',headers=h,json=body).status_code==200
    assert c.post('/api/public/feedback',headers=h,json={**body,'choice':'dislike','comment':'Too spicy'}).status_code==200
    state=c.get('/api/owner/state').json()
    assert state['analytics']['summary']['likes']==0 and state['analytics']['summary']['dislikes']==1
    assert len(get_receipt(c,o['token'])['feedback'])==1


def test_unclaimed_qr_expires_but_pending_claim_never_auto_expires():
    c,b=business();iid,_=dish(c);publish(c);set_qr(c)
    a=placed(c,b,iid,method='duitnow');d=placed(c,b,iid,method='duitnow')
    assert c.post('/api/public/payment-claim',headers={'X-Order-Token':d['token']},json={'reference':'CLAIM-123'}).status_code==200
    with connection() as db:
        db.execute('UPDATE orders SET expires_at=? WHERE id IN (?,?)',((now()-timedelta(hours=1)).isoformat(timespec='seconds'),a['id'],d['id']))
        db.commit()
    assert get_receipt(c,a['token'])['status']=='cancelled'
    assert get_receipt(c,d['token'])['status']=='new'
    assert get_receipt(c,d['token'])['payment_status']=='pending_review'


def test_rejected_claim_can_be_resubmitted_without_being_marked_paid():
    c,b=business();iid,_=dish(c);publish(c);set_qr(c);o=placed(c,b,iid,method='duitnow')
    h={'X-Order-Token':o['token']}
    assert c.post('/api/public/payment-claim',headers=h,json={'reference':'REF-1'}).status_code==200
    assert c.post('/api/owner/orders/'+o['id']+'/payment',json={'decision':'reject','note':'Reference not found.'}).status_code==200
    assert get_receipt(c,o['token'])['payment_status']=='rejected'
    assert c.post('/api/public/payment-claim',headers=h,json={'reference':'REF-2'}).status_code==200
    assert get_receipt(c,o['token'])['payment_status']=='pending_review'


def test_csv_validates_all_rows_and_handles_quoted_commas():
    c,b=business()
    invalid='name,price,portions\nGood dish,12.90,5\nBad dish,-1,4\n'
    assert c.post('/api/owner/menu/import',json={'date':DAY,'csv':invalid}).status_code==400
    assert c.get('/api/owner/state').json()['menu']['items']==[]
    valid='name,price,portions,description,category\n"Rice, chicken",12.90,5,"Fresh, tasty",Mains\n'
    r=c.post('/api/owner/menu/import',json={'date':DAY,'csv':valid})
    assert r.status_code==200 and r.json()['count']==1
    assert c.get('/api/owner/state').json()['menu']['items'][0]['name']=='Rice, chicken'


def test_copy_preserves_prices_and_is_unpublished_and_non_destructive():
    c,b=business();iid,_=dish(c);publish(c)
    future=(now().date()+timedelta(days=1)).isoformat()
    r=c.post('/api/owner/menu/copy',json={'source':DAY,'target':future})
    assert r.status_code==200 and r.json()['count']==1
    state=c.get('/api/owner/state',params={'date':future}).json()
    assert not state['menu']['published'] and state['menu']['items'][0]['price_sen']==1290
    assert c.post('/api/owner/menu/copy',json={'source':DAY,'target':future}).status_code==409


def test_raster_upload_validation_blocks_svg_and_oversized_dimensions():
    c,b=business()
    svg='data:image/svg+xml;base64,'+base64.b64encode(b'<svg onload="alert(1)"/>').decode()
    assert c.post('/api/owner/image',json={'data':svg}).status_code==400
    assert c.post('/api/owner/image',json={'data':'data:image/png;base64,not-an-image'}).status_code==400
    assert c.post('/api/owner/image',json={'data':png_data(5001,1)}).status_code==400
    assert c.post('/api/owner/image',json={'data':png_data()}).status_code==200


def test_export_escapes_spreadsheet_formula_injection():
    c,b=business();iid,_=dish(c);publish(c)
    placed(c,b,iid,name='=1+2')
    response=c.get('/api/owner/export')
    assert response.status_code==200
    rows=list(csv.reader(io.StringIO(response.text.lstrip('\ufeff'))))
    assert rows[1][2]=="'=1+2"
    assert rows[1][6]=='12.90'


def test_daily_menu_isolation_and_cross_business_items_rejected():
    c,b=business();iid,_=dish(c);publish(c)
    future=(now().date()+timedelta(days=2)).isoformat()
    ii,_=dish(c,day=future);publish(c,future)
    assert checkout(c,b,ii).status_code==409
    other,ob=business();oi,_=dish(other);publish(other)
    assert checkout(c,b,oi).status_code==409
    placed(c,b,ii,day=future)
    assert c.get('/api/owner/state').json()['analytics']['summary']['portions']==0
    assert c.get('/api/owner/state',params={'date':future}).json()['analytics']['summary']['portions']==1


def test_status_cannot_skip_steps_or_reopen_completed_orders():
    c,b=business();iid,_=dish(c);publish(c);o=placed(c,b,iid)
    assert c.post('/api/owner/orders/'+o['id']+'/status',json={'status':'completed'}).status_code==409
    complete(c,o['id'])
    assert c.post('/api/owner/orders/'+o['id']+'/status',json={'status':'new'}).status_code==409


def test_accepting_orders_requires_a_payment_method():
    c,b=business()
    settings={k:b[k] for k in ['name','description','address','pickup_info','merchant_name','payment_qr','accepting_orders','allow_pickup_payment']}
    settings.update(accepting_orders=True,allow_pickup_payment=False,payment_qr='')
    assert c.put('/api/owner/settings',json=settings).status_code==400


def test_security_headers_and_authentication_are_not_cached():
    c,b=business()
    r=c.get('/api/owner/state')
    assert r.headers['cache-control']=='no-store'
    assert r.headers['x-frame-options']=='DENY'
    assert r.headers['referrer-policy']=='no-referrer'
    assert "frame-ancestors 'none'" in r.headers['content-security-policy']
    assert c.post('/api/auth/demo',json={}).status_code==404


def test_existing_qr_order_keeps_original_payee_after_settings_change():
    c,b=business();iid,_=dish(c);publish(c)
    original=set_qr(c)
    o=placed(c,b,iid,method='duitnow')
    current=c.get('/api/owner/state').json()['business']
    settings={k:current[k] for k in ['name','description','address','pickup_info','merchant_name','payment_qr','accepting_orders','allow_pickup_payment']}
    settings.update(payment_qr='',merchant_name='UPDATED MERCHANT',allow_pickup_payment=True)
    assert c.put('/api/owner/settings',json=settings).status_code==200
    receipt=get_receipt(c,o['token'])
    assert receipt['payment_qr_snapshot']==original
    assert receipt['merchant_name_snapshot']=='TEST ONLY - NO PAYMENT'
    r=c.post('/api/public/payment-claim',headers={'X-Order-Token':o['token']},json={'reference':'ORIGINAL-PAYEE-TX'})
    assert r.status_code==200,r.text
    assert get_receipt(c,o['token'])['payment_status']=='pending_review'


def test_checkout_limit_is_per_business_not_platform_wide():
    a,ba=business();ia,_=dish(a,stock=50);publish(a)
    b,bb=business();ib,_=dish(b,stock=50);publish(b)
    for _ in range(20):
        assert checkout(a,ba,ia).status_code==200
    assert checkout(a,ba,ia).status_code==429
    # One busy kitchen on a shared IP (office Wi-Fi, carrier NAT, proxy) must not block another.
    assert checkout(b,bb,ib).status_code==200


def test_idempotent_replay_is_never_rate_limited_or_duplicated():
    c,b=business();iid,_=dish(c,stock=50);publish(c)
    first=placed(c,b,iid,key='replay-key-0000000001')
    for _ in range(19):
        placed(c,b,iid)
    assert checkout(c,b,iid).status_code==429
    again=checkout(c,b,iid,key='replay-key-0000000001')
    assert again.status_code==200,again.text
    assert again.json()['id']==first['id']
    assert len(c.get('/api/owner/state').json()['orders'])==20
    assert checkout(c,b,iid,quantity=2,key='replay-key-0000000001').status_code==409


def test_receipt_token_guessing_is_limited_without_blocking_real_customers():
    c,b=business();iid,_=dish(c);publish(c);set_qr(c);o=placed(c,b,iid,method='duitnow')
    guess={'X-Order-Token':'0'*32+'.'+'0'*64}
    for _ in range(20):
        assert client().post('/api/public/payment-claim',headers=guess,json={'reference':'GUESS-1234'}).status_code==404
    assert client().post('/api/public/payment-claim',headers=guess,json={'reference':'GUESS-1234'}).status_code==429
    for _ in range(40):
        assert client().post('/api/public/feedback',headers=guess,json={'item_id':iid,'choice':'like'}).status_code==404
    assert client().post('/api/public/feedback',headers=guess,json={'item_id':iid,'choice':'like'}).status_code==429
    r=client().post('/api/public/payment-claim',headers={'X-Order-Token':o['token']},json={'reference':'REAL-CLAIM-1'})
    assert r.status_code==200,r.text


def test_production_without_trusted_proxy_warns():
    from server.app import proxy_warning
    assert 'TRUSTED_PROXY_IPS' in proxy_warning(production=True,trusted='')
    assert proxy_warning(production=True,trusted='127.0.0.1') is None
    assert proxy_warning(production=False,trusted='') is None


def test_device_frame_is_off_by_default_and_framing_stays_denied():
    c=client()
    for path in ('/dev/iphone-17','/dev/iphone-17.js'):
        assert c.get(path).status_code==404
    r=c.get('/')
    assert r.headers['x-frame-options']=='DENY'
    assert "frame-ancestors 'none'" in r.headers['content-security-policy']


def test_device_frame_dev_flag_serves_frame_and_allows_same_origin_only(monkeypatch):
    import server.app as appmod
    monkeypatch.setattr(appmod,'DEVICE_FRAME',True)
    c=client()
    page=c.get('/dev/iphone-17')
    assert page.status_code==200 and 'iPhone 17' in page.text
    assert '<script src="/dev/iphone-17.js"></script>' in page.text
    assert page.headers['x-robots-tag']=='noindex'
    js=c.get('/dev/iphone-17.js')
    assert js.status_code==200 and js.headers['content-type'].startswith('text/javascript')
    r=c.get('/order/some-kitchen')
    assert r.headers['x-frame-options']=='SAMEORIGIN'
    csp=r.headers['content-security-policy']
    assert "frame-ancestors 'self'" in csp and "script-src 'self';" in csp
    monkeypatch.setattr(appmod,'PRODUCTION',True)
    assert c.get('/dev/iphone-17').status_code==404
    assert c.get('/').headers['x-frame-options']=='DENY'


SETTING_KEYS=['name','description','address','pickup_info','merchant_name','payment_qr','accepting_orders','allow_pickup_payment','allow_delivery','delivery_info','service_start','service_end']


def enable_delivery(c,info='Free delivery to selected areas in Teluk Intan.'):
    b=c.get('/api/owner/state').json()['business']
    body={k:b[k] for k in SETTING_KEYS}
    body.update(allow_delivery=True,delivery_info=info)
    r=c.put('/api/owner/settings',json=body)
    assert r.status_code==200,r.text


def deliver(c,b,iid,address,key=None):
    return c.post('/api/public/store/'+b['slug']+'/orders',headers={'Idempotency-Key':key or secrets.token_hex(16)},json={
        'date':DAY,'customer_name':'Delivery Customer','phone':'0123456789','notes':'','payment_method':'pickup',
        'fulfilment':'delivery','delivery_address':address,'items':[{'item_id':iid,'quantity':1}]})


def test_delivery_is_off_until_the_kitchen_enables_it():
    c,b=business();iid,_=dish(c);publish(c)
    store=client().get('/api/public/store/'+b['slug']).json()['business']
    assert store['allow_delivery'] in (0,False)
    r=deliver(c,b,iid,'No. 12, Jalan Merdeka, Teluk Intan')
    assert r.status_code==409 and 'does not deliver' in r.json()['detail']
    assert checkout(c,b,iid).status_code==200  # pickup still works exactly as before


def test_delivery_requires_an_address_and_is_stored_for_owner_and_customer():
    c,b=business();iid,_=dish(c);publish(c);enable_delivery(c)
    store=client().get('/api/public/store/'+b['slug']).json()['business']
    assert store['allow_delivery'] and store['delivery_info'].startswith('Free delivery')
    for bad in ['','   ','Teluk']:
        r=deliver(c,b,iid,bad)
        assert r.status_code==400 and 'delivery address' in r.json()['detail'],r.text
    o=deliver(c,b,iid,'  No. 12, Jalan Merdeka, Taman Sentosa, Teluk Intan  ')
    assert o.status_code==200,o.text
    receipt=get_receipt(c,o.json()['token'])
    assert receipt['fulfilment']=='delivery'
    assert receipt['delivery_address']=='No. 12, Jalan Merdeka, Taman Sentosa, Teluk Intan'
    owner=[x for x in c.get('/api/owner/state').json()['orders'] if x['id']==o.json()['id']][0]
    assert owner['fulfilment']=='delivery' and owner['delivery_address'].startswith('No. 12')
    rows=list(csv.reader(io.StringIO(c.get('/api/owner/export').text.lstrip('﻿'))))
    assert rows[0][-2:]==['Fulfilment','Delivery address']  # appended: existing columns keep their positions
    assert ['delivery','No. 12, Jalan Merdeka, Taman Sentosa, Teluk Intan'] in [r[-2:] for r in rows[1:]]


def test_pickup_orders_never_keep_a_delivery_address():
    c,b=business();iid,_=dish(c);publish(c);enable_delivery(c)
    r=c.post('/api/public/store/'+b['slug']+'/orders',headers={'Idempotency-Key':secrets.token_hex(16)},json={
        'date':DAY,'customer_name':'Pickup Customer','phone':'0123456789','payment_method':'pickup',
        'fulfilment':'pickup','delivery_address':'No. 12, Jalan Merdeka, Teluk Intan','items':[{'item_id':iid,'quantity':1}]})
    assert r.status_code==200,r.text
    receipt=get_receipt(c,r.json()['token'])
    assert receipt['fulfilment']=='pickup' and receipt['delivery_address']==''


def test_delivery_address_is_escaped_in_export():
    c,b=business();iid,_=dish(c);publish(c);enable_delivery(c)
    assert deliver(c,b,iid,'=HYPERLINK("http://evil.test","Taman")').status_code==200
    text=c.get('/api/owner/export').text
    assert '\'=HYPERLINK' in text


def test_migration_adds_delivery_columns_to_an_old_database_without_touching_rows():
    import sqlite3
    from server.core import migrate
    path=Path(_TEST_DIR.name)/'old-release.sqlite3'
    db=sqlite3.connect(path)
    db.executescript('''CREATE TABLE businesses(id TEXT PRIMARY KEY, name TEXT NOT NULL);
        CREATE TABLE orders(id TEXT PRIMARY KEY, business_id TEXT NOT NULL, amount_sen INTEGER NOT NULL);
        CREATE TABLE menu_days(business_id TEXT NOT NULL, date TEXT NOT NULL, published INTEGER NOT NULL DEFAULT 0,
            cutoff TEXT NOT NULL DEFAULT '23:59', PRIMARY KEY(business_id,date));
        INSERT INTO businesses VALUES('b1','Old Kitchen');
        INSERT INTO orders VALUES('o1','b1',1290);
        INSERT INTO menu_days VALUES('b1','2026-11-23',1,'18:30');''')
    migrate(db);migrate(db)  # idempotent: the second run must be a no-op
    db.commit()
    assert db.execute('SELECT allow_delivery,delivery_info FROM businesses').fetchone()==(0,'')
    assert db.execute('SELECT amount_sen,fulfilment,delivery_address FROM orders').fetchone()==(1290,'pickup','')
    # Existing menu dates keep their same-day cutoff; only new dates use the new default.
    assert db.execute('SELECT cutoff,cutoff_days_before FROM menu_days').fetchone()==('18:30',0)
    assert db.execute('SELECT default_cutoff,default_cutoff_days_before FROM businesses').fetchone()==('20:00',1)
    assert db.execute('SELECT service_start,service_end FROM businesses').fetchone()==('11:00','13:00')
    try:
        db.execute("UPDATE orders SET fulfilment='teleport'")
        raise AssertionError('fulfilment CHECK constraint missing')
    except sqlite3.IntegrityError:
        pass
    db.close()


def at_malaysia_time(monkeypatch,day,hhmm):
    """Freeze the server clock at a Malaysia-time minute (core and app read the same clock)."""
    import server.app as appmod, server.core as coremod
    from datetime import datetime
    fixed=datetime.fromisoformat(f'{day}T{hhmm}:00+08:00')
    monkeypatch.setattr(coremod,'now',lambda:fixed)
    monkeypatch.setattr(appmod,'now',lambda:fixed)


def test_pre_order_menu_closes_the_evening_before_at_the_kitchen_default(monkeypatch):
    from datetime import date
    today_=today();tomorrow=(date.fromisoformat(today_)+timedelta(days=1)).isoformat()
    at_malaysia_time(monkeypatch,today_,'12:00')
    c,b=business();iid,_=dish(c,day=tomorrow)
    menu=c.get('/api/owner/state?date='+tomorrow).json()['menu']
    assert (menu['cutoff'],menu['cutoff_days_before'])==('20:00',1)  # new kitchens: day before, 8 pm
    assert menu['deadline']==f'{today_}T20:00:00+08:00'
    r=c.put('/api/owner/menu',json={'date':tomorrow,'published':True})  # publishing keeps the deadline
    assert r.status_code==200,r.text
    store=client().get(f"/api/public/store/{b['slug']}?date={tomorrow}").json()
    assert store['can_order'] and store['deadline']==f'{today_}T20:00:00+08:00'
    at_malaysia_time(monkeypatch,today_,'20:00')
    assert checkout(c,b,iid,day=tomorrow).status_code==200  # the cutoff minute itself still counts
    at_malaysia_time(monkeypatch,today_,'20:01')
    assert not client().get(f"/api/public/store/{b['slug']}?date={tomorrow}").json()['can_order']
    late=checkout(c,b,iid,day=tomorrow)
    assert late.status_code==409 and 'closed' in late.json()['detail']


def test_storefront_opens_on_the_next_menu_still_taking_orders(monkeypatch):
    from datetime import date
    today_=today();d1=(date.fromisoformat(today_)+timedelta(days=1)).isoformat();d2=(date.fromisoformat(today_)+timedelta(days=2)).isoformat()
    at_malaysia_time(monkeypatch,today_,'21:00')  # after 8 pm: tomorrow's pre-orders have closed
    c,b=business()
    for day in (today_,d1,d2):
        dish(c,day=day)
        assert c.put('/api/owner/menu',json={'date':day,'published':True}).status_code==200
    store=client().get('/api/public/store/'+b['slug']).json()
    assert store['date']==d2 and store['can_order']
    explicit=client().get(f"/api/public/store/{b['slug']}?date={d1}").json()
    assert explicit['date']==d1 and not explicit['can_order']
    at_malaysia_time(monkeypatch,today_,'09:00')  # a same-day menu for today is open, but never shown
    c3,b3=business();dish(c3,day=today_)
    assert c3.put('/api/owner/menu',json={'date':today_,'published':True,'cutoff':'23:59','cutoff_days_before':0}).status_code==200
    assert client().get(f"/api/public/store/{b3['slug']}?date={today_}").json()['can_order']
    assert client().get('/api/public/store/'+b3['slug']).json()['date']==d1
    c2,b2=business()  # nothing open: show tomorrow's menu (not published yet), never today's
    fallback=client().get('/api/public/store/'+b2['slug']).json()
    assert fallback['date']==d1 and not fallback['published'] and not fallback['can_order']


def test_kitchen_default_deadline_applies_to_new_dates_and_owner_can_override():
    from datetime import date
    day=(date.fromisoformat(DAY)+timedelta(days=3)).isoformat()
    c,b=business()
    st=c.get('/api/owner/state').json()['business']
    body={k:st[k] for k in SETTING_KEYS};body.update(default_cutoff='14:30',default_cutoff_days_before=0)
    assert c.put('/api/owner/settings',json=body).status_code==200
    dish(c,day=day)
    menu=c.get('/api/owner/state?date='+day).json()['menu']
    assert (menu['cutoff'],menu['cutoff_days_before'])==('14:30',0)
    assert c.put('/api/owner/menu',json={'date':day,'published':False,'cutoff':'19:00','cutoff_days_before':2}).status_code==200
    assert c.put('/api/owner/menu',json={'date':day,'published':True}).status_code==200
    menu=c.get('/api/owner/state?date='+day).json()['menu']
    assert (menu['cutoff'],menu['cutoff_days_before'],menu['published'])==('19:00',2,True)
    for bad in ({'cutoff_days_before':8},{'cutoff_days_before':-1},{'cutoff':'25:00'}):
        assert c.put('/api/owner/menu',json={'date':day,'published':True,**bad}).status_code==422


def test_delivery_time_window_defaults_to_11_to_1_and_is_shown_to_customers():
    c,b=business();iid,_=dish(c);publish(c)
    store=client().get(f"/api/public/store/{b['slug']}?date={DAY}").json()['business']
    assert (store['service_start'],store['service_end'])==('11:00','13:00')
    st=c.get('/api/owner/state').json()['business']
    body={k:st[k] for k in SETTING_KEYS};body.update(service_start='10:30',service_end='12:30')
    assert c.put('/api/owner/settings',json=body).status_code==200
    o=placed(c,b,iid)
    receipt=client().get('/api/public/receipt',headers={**H,'X-Order-Token':o['token']}).json()['business']
    assert (receipt['service_start'],receipt['service_end'])==('10:30','12:30')
    for start,end in (('13:00','11:00'),('12:00','12:00')):
        body.update(service_start=start,service_end=end)
        r=c.put('/api/owner/settings',json=body)
        assert r.status_code==400 and 'end after it starts' in r.json()['detail']
    body.update(service_start='9:00',service_end='12:00')
    assert c.put('/api/owner/settings',json=body).status_code==422
