"""kakiorder HTTP API and frontend. Run with: python run.py [--demo]."""
import csv
import hashlib
import io
import json
import logging
import os
import re
import secrets
import sqlite3
import threading
import time
from collections import defaultdict, deque
from datetime import date as Date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Literal
from urllib.parse import urlparse

import qrcode
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .core import (ROOT, DATA, connection, init_db, now, today, timestamp, hash_password,
                   check_password, receipt_token, token_order_id, public_business,
                   owner_business, expire_orders, menu_items, order_data, audit, save_image,
                   order_deadline, ordering_open)

DEMO = os.environ.get('DEMO_MODE', '0') == '1'
BASE_URL = os.environ.get('PUBLIC_BASE_URL', '').rstrip('/')
PRODUCTION = os.environ.get('KAKIORDER_ENV', '') == 'production'
if PRODUCTION and (DEMO or not BASE_URL.startswith('https://')):
    raise RuntimeError('Production requires DEMO_MODE=0 and an HTTPS PUBLIC_BASE_URL.')
# Dev-only iPhone 17 device-frame preview (dev/device-preview/). While enabled, the
# app may be framed by its own origin; otherwise framing stays fully denied.
DEVICE_FRAME = os.environ.get('KAKIORDER_DEVICE_FRAME', '0') == '1'
if PRODUCTION and DEVICE_FRAME:
    raise RuntimeError('KAKIORDER_DEVICE_FRAME is a development preview; it cannot run in production.')
TRUSTED_PROXY_IPS = os.environ.get('TRUSTED_PROXY_IPS', '').strip()


def proxy_warning(production=PRODUCTION, trusted=TRUSTED_PROXY_IPS):
    """Behind a reverse proxy, every customer appears to come from the proxy's IP
    unless its address is trusted, so per-IP rate limits would be shared by all."""
    if production and not trusted:
        return ('KAKIORDER_ENV=production without TRUSTED_PROXY_IPS: if a reverse proxy sits in front, '
                'all customers share its IP and per-IP rate limits apply to them together. '
                "Set TRUSTED_PROXY_IPS to the proxy's address (see docs/DEPLOYMENT.md).")
    return None


if proxy_warning():
    logging.getLogger('uvicorn.error').warning(proxy_warning())
init_db()
if DEMO:
    from .seed import seed_demo
    seed_demo()
app = FastAPI(title='kakiorder', version='1.0.0', docs_url=None, redoc_url=None, openapi_url=None if PRODUCTION else '/api/openapi.json')
RATE_BUCKETS = defaultdict(deque)
RATE_LOCK = threading.Lock()
DUMMY_HASH = hash_password('a dummy password that never signs anyone in')
MAX_BODY = 5 * 1024 * 1024


def fail(message, status=400):
    raise HTTPException(status_code=status, detail=message)


def check_day(day, writable=False):
    try:
        parsed = Date.fromisoformat(day)
        if parsed.isoformat() != day:
            raise ValueError()
    except (ValueError, TypeError):
        fail('Choose a valid menu date.')
    if writable and not (now().date() <= parsed <= now().date() + timedelta(days=90)):
        fail('Menus can be scheduled from today up to 90 days ahead.')
    return day


# (requests, window seconds) per client IP. Customer actions are also partitioned by
# business, so one busy kitchen, office Wi-Fi or carrier NAT does not block another.
RATE_LIMITS = {
    'auth': (12, 900),
    'demo': (30, 60),
    'upload': (30, 3600),
    'checkout': (20, 3600),
    'claim': (20, 3600),
    'feedback': (40, 3600),
}


def rate_limit(request, scope, partition=None):
    # One-process limiter. Use a shared Redis-backed limiter for multiple replicas.
    count, seconds = RATE_LIMITS[scope]
    ip = request.client.host if request.client else 'unknown'
    key = (scope, partition, ip)
    clock = time.monotonic()
    with RATE_LOCK:
        bucket = RATE_BUCKETS[key]
        while bucket and bucket[0] <= clock-seconds:
            bucket.popleft()
        if len(bucket) >= count:
            fail('Too many requests. Please try again shortly.', 429)
        bucket.append(clock)
        if len(RATE_BUCKETS) > 10000:
            for k in list(RATE_BUCKETS):
                if not RATE_BUCKETS[k] or RATE_BUCKETS[k][-1] <= clock-3600:
                    RATE_BUCKETS.pop(k, None)


@app.middleware('http')
async def safety_headers(request: Request, call_next):
    if request.url.path.startswith('/api/') and request.method in ('POST','PUT','PATCH','DELETE'):
        origin = request.headers.get('origin')
        allowed = {str(request.base_url).rstrip('/')}
        if BASE_URL:
            parsed = urlparse(BASE_URL)
            allowed.add(parsed.scheme + '://' + parsed.netloc)
        if origin and origin not in allowed:
            return JSONResponse({'detail':'This request origin is not allowed.'}, status_code=403)
        if request.headers.get('x-kakiorder-request') != '1':
            return JSONResponse({'detail':'Missing request protection header.'}, status_code=403)
        if not request.headers.get('content-type','').startswith('application/json'):
            return JSONResponse({'detail':'Send JSON requests.'}, status_code=415)
        if request.headers.get('content-length','').isdigit() and int(request.headers['content-length']) > MAX_BODY:
            return JSONResponse({'detail':'Request exceeds the 5 MB limit.'}, status_code=413)
        data = bytearray()
        async for chunk in request.stream():
            data.extend(chunk)
            if len(data) > MAX_BODY:
                return JSONResponse({'detail':'Request exceeds the 5 MB limit.'}, status_code=413)
        request._body = bytes(data)
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    framable = DEVICE_FRAME and not PRODUCTION
    response.headers['X-Frame-Options'] = 'SAMEORIGIN' if framable else 'DENY'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors " + ("'self'" if framable else "'none'") + "; form-action 'self'"
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    if PRODUCTION:
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    return response


class Model(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class Login(Model):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class Register(Login):
    owner_name: str = Field(min_length=2,max_length=60)
    name: str = Field(min_length=2,max_length=100)
    slug: str = Field(min_length=3,max_length=50,pattern=r'^[a-z0-9]+(?:-[a-z0-9]+)*$')


class Item(Model):
    date: str
    name: str = Field(min_length=2,max_length=100)
    description: str = Field(default='',max_length=350)
    category: Literal['Mains','Sides','Drinks','Desserts'] = 'Mains'
    price_sen: int = Field(gt=0,le=100000,strict=True)
    stock: int = Field(ge=0,le=10000,strict=True)
    available: bool = True
    image: str = '/assets/food-nasi.svg'


TIME_PATTERN = r'^(?:[01]\d|2[0-3]):[0-5]\d$'


class MenuDay(Model):
    date: str
    published: bool
    # Omitted values keep the date's current deadline (or the kitchen default for a new date).
    cutoff: str | None = Field(default=None,pattern=TIME_PATTERN)
    cutoff_days_before: int | None = Field(default=None,ge=0,le=7,strict=True)


class Settings(Model):
    name: str = Field(min_length=2,max_length=100)
    description: str = Field(max_length=250)
    address: str = Field(max_length=250)
    pickup_info: str = Field(max_length=250)
    merchant_name: str = Field(max_length=120)
    payment_qr: str = Field(max_length=100)
    accepting_orders: bool
    allow_pickup_payment: bool
    allow_delivery: bool = False
    delivery_info: str = Field(default='',max_length=250)
    default_cutoff: str = Field(default='20:00',pattern=TIME_PATTERN)
    default_cutoff_days_before: int = Field(default=1,ge=0,le=7,strict=True)
    service_start: str = Field(default='11:00',pattern=TIME_PATTERN)
    service_end: str = Field(default='13:00',pattern=TIME_PATTERN)


class Line(Model):
    item_id: str = Field(min_length=1,max_length=100)
    quantity: int = Field(ge=1,le=30,strict=True)


class Checkout(Model):
    date: str
    customer_name: str = Field(min_length=2,max_length=80)
    phone: str = Field(min_length=8,max_length=25,pattern=r'^[+\d\s()\-]+$')
    notes: str = Field(default='',max_length=500)
    payment_method: Literal['duitnow','pickup']
    fulfilment: Literal['pickup','delivery'] = 'pickup'
    delivery_address: str = Field(default='',max_length=300)
    items: list[Line] = Field(min_length=1,max_length=50)


class PaymentClaim(Model):
    reference: str = Field(min_length=4,max_length=80)
    receipt: str = ''


class PaymentDecision(Model):
    decision: Literal['confirm','reject']
    reference: str = Field(default='',max_length=80)
    note: str = Field(default='',max_length=250)
    checked_merchant_statement: bool = False


class StatusChange(Model):
    status: Literal['new','preparing','ready','completed','cancelled']


class Feedback(Model):
    item_id: str = Field(max_length=100)
    choice: Literal['like','dislike']
    comment: str = Field(default='',max_length=300)


class ImageUpload(Model):
    data: str


class CSVImport(Model):
    date: str
    csv: str = Field(max_length=100000)


class CopyMenu(Model):
    source: str
    target: str


def authenticated(request: Request):
    token = request.cookies.get('ko_session', '')
    with connection() as db:
        row = db.execute('''SELECT b.* FROM sessions s JOIN businesses b ON b.id=s.business_id
            WHERE s.token_hash=? AND s.expires_at>?''', (hashlib.sha256(token.encode()).hexdigest(),timestamp())).fetchone()
        if not row or (row['is_demo'] and not DEMO):
            fail('Please sign in to your business.',401)
        return dict(row)


def login_response(business):
    token = secrets.token_urlsafe(32)
    with connection() as db:
        db.execute('DELETE FROM sessions WHERE expires_at<?',(timestamp(),))
        db.execute('INSERT INTO sessions VALUES(?,?,?)', (hashlib.sha256(token.encode()).hexdigest(),business['id'],
                   (now()+timedelta(days=7)).isoformat(timespec='seconds')))
        db.commit()
    response = JSONResponse({'business':owner_business(business)})
    response.set_cookie('ko_session',token,max_age=604800,httponly=True,samesite='lax',
                        secure=BASE_URL.startswith('https://'),path='/')
    return response


def image_path_valid(path, payment=False):
    if not path and payment:
        return True
    if re.fullmatch(r'/uploads/[a-f0-9]{32}\.png',path):
        return (DATA/'uploads'/path.rsplit('/',1)[1]).exists()
    return not payment and path in ['/assets/food-'+x+'.svg' for x in ['nasi','mee','ayam','laksa','teh','kuih']]


def store_by_slug(db, slug):
    business = db.execute('SELECT * FROM businesses WHERE slug=?',(slug,)).fetchone()
    if not business or (business['is_demo'] and not DEMO):
        fail('This kitchen could not be found.',404)
    return business


def token_business(request):
    """Business of a validly signed receipt token, else None. Invalid tokens share one
    per-IP bucket, so guessing stays limited without throttling real customers."""
    oid = token_order_id(request.headers.get('x-order-token',''))
    if not oid:
        return None
    with connection() as db:
        row = db.execute('SELECT business_id FROM orders WHERE id=?',(oid,)).fetchone()
    return row['business_id'] if row else None


def order_from_token(db, request):
    oid = token_order_id(request.headers.get('x-order-token',''))
    order = db.execute('SELECT * FROM orders WHERE id=?',(oid,)).fetchone() if oid else None
    if not order:
        fail('This private order link is invalid.',404)
    business = db.execute('SELECT * FROM businesses WHERE id=?',(order['business_id'],)).fetchone()
    if business['is_demo'] and not DEMO:
        fail('This private order link is invalid.',404)
    return order, business


def menu_day(db, biz, day):
    """A date's publish state and deadline; a date with no row yet uses the kitchen defaults."""
    md = db.execute('SELECT * FROM menu_days WHERE business_id=? AND date=?',(biz['id'],day)).fetchone()
    if md:
        return {'published':bool(md['published']),'cutoff':md['cutoff'],'cutoff_days_before':md['cutoff_days_before']}
    return {'published':False,'cutoff':biz['default_cutoff'],'cutoff_days_before':biz['default_cutoff_days_before']}


def ensure_menu_day(db, biz, day):
    db.execute('INSERT OR IGNORE INTO menu_days(business_id,date,cutoff,cutoff_days_before) VALUES(?,?,?,?)',
               (biz['id'],day,biz['default_cutoff'],biz['default_cutoff_days_before']))


def with_deadline(md, day):
    return {**md,'deadline':order_deadline(day,md['cutoff'],md['cutoff_days_before']),
            'ordering_open':ordering_open(day,md['cutoff'],md['cutoff_days_before'])}


def next_orderable_day(db, biz):
    """The storefront shows one menu: the first published menu still taking orders, so a link
    shared the evening before lands on tomorrow's menu. With none open, it shows tomorrow's
    (closed or not yet published), never today's: kitchens cook pre-ordered food."""
    for r in db.execute('''SELECT m.date,m.cutoff,m.cutoff_days_before FROM menu_days m
            WHERE m.business_id=? AND m.published=1 AND m.date>=? AND EXISTS(SELECT 1 FROM menu_items i
            WHERE i.business_id=m.business_id AND i.date=m.date AND i.available=1) ORDER BY m.date LIMIT 30''',
            (biz['id'],(now().date()+timedelta(days=1)).isoformat())):
        if ordering_open(r['date'],r['cutoff'],r['cutoff_days_before']):
            return r['date']
    return (now().date()+timedelta(days=1)).isoformat()


def share_link(request, biz):
    return (BASE_URL or str(request.base_url).rstrip('/')) + '/order/' + biz['slug']


@app.get('/api/config')
def config():
    return {'demo_enabled':DEMO,'today':today(),'currency':'MYR','timezone':'Asia/Kuala_Lumpur'}


@app.post('/api/auth/register')
def register(body: Register, request: Request):
    rate_limit(request,'auth')
    if len(body.password)<12:
        fail('Use a password with at least 12 characters.')
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',body.email):
        fail('Enter a valid email address.')
    with connection() as db:
        try:
            bid = secrets.token_hex(16)
            db.execute('''INSERT INTO businesses(id,email,password_hash,owner_name,name,slug,created_at)
                VALUES(?,?,?,?,?,?,?)''',(bid,body.email.casefold(),hash_password(body.password),body.owner_name,body.name,body.slug,timestamp()))
            db.commit()
        except sqlite3.IntegrityError:
            fail('This email or kitchen link is already registered.',409)
        business = db.execute('SELECT * FROM businesses WHERE id=?',(bid,)).fetchone()
    return login_response(business)


@app.post('/api/auth/login')
def login(body: Login, request: Request):
    rate_limit(request,'auth')
    with connection() as db:
        business = db.execute('SELECT * FROM businesses WHERE email=?',(body.email.casefold(),)).fetchone()
        valid = check_password(body.password, business['password_hash'] if business else DUMMY_HASH)
        if not valid or not business or business['is_demo']:
            fail('Email or password is incorrect.',401)
    return login_response(business)


@app.post('/api/auth/demo')
def demo_login(request: Request):
    if not DEMO:
        fail('Demo mode is disabled.',404)
    rate_limit(request,'demo')
    with connection() as db:
        business = db.execute("SELECT * FROM businesses WHERE id='demo-dapur-kita'").fetchone()
    return login_response(business)


@app.post('/api/auth/logout')
def logout(request: Request):
    with connection() as db:
        db.execute('DELETE FROM sessions WHERE token_hash=?',(hashlib.sha256(request.cookies.get('ko_session','').encode()).hexdigest(),))
        db.commit()
    response = JSONResponse({'ok':True})
    response.delete_cookie('ko_session',path='/')
    return response


def analytics(db, bid, day):
    start = (Date.fromisoformat(day)-timedelta(days=6)).isoformat()
    def summary(d):
        r = dict(db.execute('''SELECT COUNT(*) AS orders, COALESCE(SUM(amount_sen),0) AS ordered_sen,
            COALESCE(SUM(CASE WHEN payment_status='paid' THEN amount_sen ELSE 0 END),0) AS paid_sen
            FROM orders WHERE business_id=? AND date=? AND status!='cancelled' ''',(bid,d)).fetchone())
        r['portions'] = db.execute('''SELECT COALESCE(SUM(l.quantity),0) FROM order_lines l JOIN orders o ON o.id=l.order_id
            WHERE o.business_id=? AND o.date=? AND o.status!='cancelled' ''',(bid,d)).fetchone()[0]
        votes = db.execute('''SELECT f.choice,COUNT(*) n FROM feedback f JOIN orders o ON o.id=f.order_id
            WHERE o.business_id=? AND o.date=? GROUP BY f.choice''',(bid,d)).fetchall()
        r.update(likes=0,dislikes=0)
        for v in votes:
            r['likes' if v['choice']=='like' else 'dislikes'] = v['n']
        return r
    trend=[]
    for delta in range(7):
        d=(Date.fromisoformat(start)+timedelta(days=delta)).isoformat()
        trend.append({'date':d,**summary(d)})
    food = {}
    for r in db.execute('''SELECT l.name,SUM(l.quantity) portions,SUM(l.quantity*l.unit_sen) value_sen
        FROM order_lines l JOIN orders o ON o.id=l.order_id
        WHERE o.business_id=? AND o.date BETWEEN ? AND ? AND o.status!='cancelled' GROUP BY l.name''',(bid,start,day)):
        food[r['name']] = {**dict(r),'likes':0,'dislikes':0}
    for r in db.execute('''SELECT l.name,f.choice,COUNT(*) n FROM feedback f JOIN orders o ON o.id=f.order_id
        JOIN order_lines l ON l.order_id=f.order_id AND l.item_id=f.item_id
        WHERE o.business_id=? AND o.date BETWEEN ? AND ? GROUP BY l.name,f.choice''',(bid,start,day)):
        if r['name'] in food:
            food[r['name']]['likes' if r['choice']=='like' else 'dislikes']=r['n']
    comments=[dict(r) for r in db.execute('''SELECT l.name,f.choice,f.comment,o.customer_name,f.created_at
        FROM feedback f JOIN orders o ON o.id=f.order_id JOIN order_lines l ON l.order_id=f.order_id AND l.item_id=f.item_id
        WHERE o.business_id=? AND o.date BETWEEN ? AND ? AND f.comment!='' ORDER BY f.created_at DESC LIMIT 12''',(bid,start,day))]
    return {'summary':trend[-1], 'trend':trend, 'preferences':sorted(food.values(),key=lambda x:-x['portions']),
            'comments':comments,'range_start':start,'range_end':day}


@app.get('/api/owner/state')
def owner_state(request: Request, date: str | None=None, business=Depends(authenticated)):
    day = check_day(date or today())
    with connection() as db:
        expire_orders(db)
        db.commit()
        md = with_deadline(menu_day(db,business,day),day)
        orders = [order_data(db,r,True) for r in db.execute('SELECT * FROM orders WHERE business_id=? AND date=? ORDER BY created_at DESC',(business['id'],day))]
        return {'business':owner_business(business),'date':day,'today':today(),
            'menu': {'date':day,**md,'items':menu_items(db,business['id'],day)},
            'orders':orders,'analytics':analytics(db,business['id'],day),'share_url':share_link(request,business)}


@app.put('/api/owner/settings')
def settings(body: Settings, business=Depends(authenticated)):
    if business['is_demo'] and body.payment_qr:
        fail('Use your own business account to configure a real payment QR.')
    if body.accepting_orders and not body.payment_qr and not body.allow_pickup_payment:
        fail('Enable at least one payment method before accepting orders.')
    if not image_path_valid(body.payment_qr,True):
        fail('Upload a valid merchant QR image first.')
    if body.payment_qr and not body.merchant_name:
        fail('Enter the registered merchant name customers should verify.')
    if body.service_end<=body.service_start:
        fail('The delivery/pickup time must end after it starts.')
    with connection() as db:
        fields = body.model_dump()
        db.execute('UPDATE businesses SET '+','.join(k+'=?' for k in fields)+' WHERE id=?',(*fields.values(),business['id']))
        audit(db,business['id'],None,'settings_updated','Payment QR changed' if body.payment_qr != business['payment_qr'] else 'Business settings changed')
        db.commit()
    return {'ok':True}


@app.post('/api/owner/image')
def upload_image(body: ImageUpload, request: Request, business=Depends(authenticated)):
    rate_limit(request,'upload',business['id'])
    try:
        return {'image':save_image(body.data)}
    except ValueError as e:
        fail(str(e))


@app.put('/api/owner/menu')
def update_menu(body: MenuDay,business=Depends(authenticated)):
    check_day(body.date,True)
    with connection() as db:
        if body.published and not db.execute('SELECT 1 FROM menu_items WHERE business_id=? AND date=? AND available=1 AND stock>0',(business['id'],body.date)).fetchone():
            fail('Add at least one available dish with portions before publishing.')
        current=menu_day(db,business,body.date)
        cutoff=body.cutoff or current['cutoff']
        days_before=current['cutoff_days_before'] if body.cutoff_days_before is None else body.cutoff_days_before
        db.execute('''INSERT INTO menu_days(business_id,date,published,cutoff,cutoff_days_before) VALUES(?,?,?,?,?)
            ON CONFLICT(business_id,date) DO UPDATE SET published=excluded.published,cutoff=excluded.cutoff,
            cutoff_days_before=excluded.cutoff_days_before''',
            (business['id'],body.date,int(body.published),cutoff,days_before))
        db.commit()
    return {'ok':True}


def save_item(body, business, iid=None):
    check_day(body.date,True)
    if not image_path_valid(body.image):
        fail('Choose a dish illustration or upload a dish image.')
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        expire_orders(db)
        ensure_menu_day(db,business,body.date)
        if iid:
            old = db.execute('SELECT * FROM menu_items WHERE id=? AND business_id=?',(iid,business['id'])).fetchone()
            if not old:
                fail('Dish not found.',404)
            if old['date']!=body.date:
                fail('A dish cannot be moved to another menu date.')
            ordered = db.execute('''SELECT COALESCE(SUM(l.quantity),0) FROM order_lines l JOIN orders o ON o.id=l.order_id
                WHERE l.item_id=? AND o.status!='cancelled' ''',(iid,)).fetchone()[0]
            if body.stock < ordered:
                fail(f'{ordered} portions are already reserved. Stock cannot be lower than that.',409)
            values = body.model_dump()
            db.execute('UPDATE menu_items SET '+','.join(k+'=?' for k in values)+' WHERE id=? AND business_id=?',(*values.values(),iid,business['id']))
        else:
            if db.execute('SELECT COUNT(*) FROM menu_items WHERE business_id=? AND date=?',(business['id'],body.date)).fetchone()[0]>=200:
                fail('A daily menu can contain up to 200 dishes.')
            iid=secrets.token_hex(16)
            values = {'id':iid,'business_id':business['id'],**body.model_dump()}
            db.execute('INSERT INTO menu_items('+','.join(values)+') VALUES('+','.join('?' for _ in values)+')',tuple(values.values()))
        db.commit()
    return {'id':iid}


@app.post('/api/owner/items')
def add_item(body: Item,business=Depends(authenticated)):
    return save_item(body,business)


@app.put('/api/owner/items/{iid}')
def edit_item(iid: str,body: Item,business=Depends(authenticated)):
    return save_item(body,business,iid)


@app.post('/api/owner/menu/copy')
def copy_menu(body: CopyMenu,business=Depends(authenticated)):
    check_day(body.source)
    check_day(body.target,True)
    if body.source==body.target:
        fail('Choose a different source date.')
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM menu_items WHERE business_id=? AND date=?',(business['id'],body.target)).fetchone():
            fail('The destination already has dishes. Copy only into an empty menu.',409)
        items=menu_items(db,business['id'],body.source)
        if not items:
            fail('There are no dishes on the source date.')
        ensure_menu_day(db,business,body.target)
        for item in items:
            db.execute('''INSERT INTO menu_items(id,business_id,date,name,description,category,price_sen,stock,available,image)
                VALUES(?,?,?,?,?,?,?,?,?,?)''',(secrets.token_hex(16),business['id'],body.target,item['name'],item['description'],
                item['category'],item['price_sen'],item['stock'],item['available'],item['image']))
        db.commit()
    return {'ok':True,'count':len(items)}


@app.post('/api/owner/menu/import')
def import_menu(body: CSVImport,business=Depends(authenticated)):
    check_day(body.date,True)
    try:
        reader=csv.DictReader(io.StringIO(body.csv.lstrip('\ufeff')))
        if not reader.fieldnames or not {'name','price','portions'}.issubset(reader.fieldnames):
            fail('CSV requires name, price and portions columns. Optional: description, category.')
        records=[]
        for n,row in enumerate(reader,2):
            try:
                price=Decimal(row['price'])
                if not price.is_finite() or price*100 != (price*100).to_integral_value():
                    raise ValueError('Price must have at most two decimal places.')
                records.append(Item(date=body.date,name=row['name'],description=row.get('description','') or '',
                    category=row.get('category','Mains') or 'Mains',price_sen=int(price*100),stock=int(row['portions'])))
            except Exception:
                fail(f'Invalid data in CSV row {n}. Check name, price, portions and category.')
            if len(records)>100:
                fail('Import up to 100 dishes at a time.')
    except csv.Error:
        fail('This CSV could not be read.')
    if not records:
        fail('The CSV has no dishes.')
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        count=db.execute('SELECT COUNT(*) FROM menu_items WHERE business_id=? AND date=?',(business['id'],body.date)).fetchone()[0]
        if count+len(records)>200:
            fail('A daily menu can contain up to 200 dishes.')
        ensure_menu_day(db,business,body.date)
        for item in records:
            v={'id':secrets.token_hex(16),'business_id':business['id'],**item.model_dump()}
            db.execute('INSERT INTO menu_items('+','.join(v)+') VALUES('+','.join('?' for _ in v)+')',tuple(v.values()))
        db.commit()
    return {'ok':True,'count':len(records)}


@app.get('/api/owner/qr')
def ordering_qr(request: Request,business=Depends(authenticated)):
    image=qrcode.make(share_link(request,business),box_size=10,border=4)
    buffer=io.BytesIO()
    image.save(buffer,format='PNG')
    return Response(buffer.getvalue(),media_type='image/png',headers={'Content-Disposition':'inline; filename="kakiorder-ordering-qr.png"'})


@app.get('/api/public/store/{slug}')
def public_store(slug: str,date: str | None=None):
    with connection() as db:
        expire_orders(db)
        db.commit()
        biz=store_by_slug(db,slug)
        day=check_day(date) if date else next_orderable_day(db,biz)
        md=with_deadline(menu_day(db,biz,day),day)
        published=md['published']
        can_order=published and bool(biz['accepting_orders']) and day>=today() and md['ordering_open']
        items=menu_items(db,biz['id'],day) if published else []
        return {'business':public_business(biz),'date':day,'today':today(),'published':published,'cutoff':md['cutoff'],
                'cutoff_days_before':md['cutoff_days_before'],'deadline':md['deadline'],
                'can_order':can_order,'items':[x for x in items if x['available']]}


@app.post('/api/public/store/{slug}/orders')
def checkout(slug: str,body: Checkout,request: Request):
    check_day(body.date,True)
    idem=request.headers.get('idempotency-key','')
    if not re.fullmatch(r'[A-Za-z0-9-]{16,80}',idem):
        fail('A valid idempotency key is required.')
    if body.fulfilment=='delivery' and len(body.delivery_address)<10:
        fail('Enter your full delivery address (house number, street and area).')
    if body.fulfilment=='pickup':
        body.delivery_address=''
    request_hash=hashlib.sha256(json.dumps(body.model_dump(),sort_keys=True).encode()).hexdigest()
    with connection() as db:
        biz=store_by_slug(db,slug)
        prior=db.execute('SELECT * FROM idempotency WHERE business_id=? AND key=?',(biz['id'],idem)).fetchone()
    # A retry of an order that already exists creates nothing, so it never counts toward the limit.
    if prior:
        if prior['request_hash']!=request_hash:
            fail('This checkout key was already used for a different order.',409)
        return {'token':receipt_token(prior['order_id']),'id':prior['order_id']}
    rate_limit(request,'checkout',biz['id'])
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        expire_orders(db)
        biz=store_by_slug(db,slug)
        prior=db.execute('SELECT * FROM idempotency WHERE business_id=? AND key=?',(biz['id'],idem)).fetchone()
        if prior:
            if prior['request_hash']!=request_hash:
                fail('This checkout key was already used for a different order.',409)
            db.commit()
            return {'token':receipt_token(prior['order_id']),'id':prior['order_id']}
        md=db.execute('SELECT * FROM menu_days WHERE business_id=? AND date=?',(biz['id'],body.date)).fetchone()
        if not md or not md['published'] or not biz['accepting_orders']:
            fail('This kitchen is not accepting orders for this menu.',409)
        if not ordering_open(body.date,md['cutoff'],md['cutoff_days_before']):
            fail('Ordering for this menu has closed.',409)
        if body.payment_method=='duitnow' and not biz['payment_qr']:
            fail('This kitchen has not configured its merchant QR yet.',409)
        if body.payment_method=='pickup' and not biz['allow_pickup_payment']:
            fail('Pay on pickup is not available.',409)
        if body.fulfilment=='delivery' and not biz['allow_delivery']:
            fail('This kitchen does not deliver. Please choose pickup.',409)
        items={x['id']:x for x in menu_items(db,biz['id'],body.date)}
        seen=set()
        total=0
        if sum(l.quantity for l in body.items)>100:
            fail('Limit each order to 100 portions. Contact the kitchen for catering.')
        for line in body.items:
            if line.item_id in seen:
                fail('Duplicate cart item.')
            seen.add(line.item_id)
            item=items.get(line.item_id)
            if not item or not item['available']:
                fail('A dish is no longer available. Please refresh your cart.',409)
            if item['stock']-item['ordered'] < line.quantity:
                fail(f"Only {max(0,item['stock']-item['ordered'])} portions of {item['name']} remain.",409)
            total+=item['price_sen']*line.quantity
        oid=secrets.token_hex(16)
        code='KO-'+secrets.token_hex(3).upper()
        expiry=(now()+timedelta(minutes=30)).isoformat(timespec='seconds') if body.payment_method=='duitnow' else None
        db.execute('''INSERT INTO orders(id,code,business_id,date,customer_name,phone,notes,amount_sen,payment_method,created_at,expires_at,payment_qr_snapshot,merchant_name_snapshot,fulfilment,delivery_address)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',(oid,code,biz['id'],body.date,body.customer_name,body.phone,body.notes,total,body.payment_method,timestamp(),expiry,biz['payment_qr'],biz['merchant_name'],body.fulfilment,body.delivery_address))
        for line in body.items:
            item=items[line.item_id]
            db.execute('INSERT INTO order_lines(order_id,item_id,name,quantity,unit_sen) VALUES(?,?,?,?,?)',
                       (oid,item['id'],item['name'],line.quantity,item['price_sen']))
        db.execute('INSERT INTO idempotency VALUES(?,?,?,?,?)',(biz['id'],idem,request_hash,oid,timestamp()))
        audit(db,biz['id'],oid,'order_created',body.payment_method+' / '+body.fulfilment)
        db.commit()
    return {'token':receipt_token(oid),'id':oid}


@app.get('/api/public/receipt')
def receipt(request: Request):
    with connection() as db:
        expire_orders(db)
        db.commit()
        order,biz=order_from_token(db,request)
        return {'order':order_data(db,order),'business':public_business(biz)}


@app.post('/api/public/payment-claim')
def claim_payment(body: PaymentClaim,request: Request):
    rate_limit(request,'claim',token_business(request))
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        expire_orders(db)
        order,biz=order_from_token(db,request)
        if order['status']=='cancelled':
            fail('This reservation has expired or was cancelled. Contact the kitchen if you have paid.',409)
        if order['payment_method']!='duitnow' or not (order['payment_qr_snapshot'] or biz['payment_qr']):
            fail('This order does not support a QR payment claim.',409)
        if order['payment_status']=='paid':
            fail('This payment is already confirmed.',409)
        if order['payment_status']=='pending_review':
            fail('Your payment is already awaiting review.',409)
        filename=''
        if body.receipt:
            try:
                filename=save_image(body.receipt,True)
            except ValueError as e:
                fail(str(e))
        db.execute("UPDATE orders SET payment_status='pending_review',payment_reference=?,receipt_file=?,payment_note='' WHERE id=?",
                   (body.reference,filename,order['id']))
        audit(db,biz['id'],order['id'],'customer_claimed_payment','Awaiting independent merchant verification')
        db.commit()
    return {'ok':True,'payment_status':'pending_review'}


@app.post('/api/owner/orders/{oid}/payment')
def verify_payment(oid: str,body: PaymentDecision,business=Depends(authenticated)):
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        expire_orders(db)
        order=db.execute('SELECT * FROM orders WHERE id=? AND business_id=?',(oid,business['id'])).fetchone()
        if not order:
            fail('Order not found.',404)
        if order['status']=='cancelled':
            fail('Cancelled orders cannot be marked paid. Resolve any received funds directly with the customer.',409)
        if order['payment_status']=='paid':
            fail('This payment is already confirmed.',409)
        if body.decision=='reject':
            if order['payment_status']!='pending_review':
                fail('Only a submitted payment claim can be rejected.',409)
            if not body.note:
                fail('Add a reason so the customer knows what to correct.')
            db.execute("UPDATE orders SET payment_status='rejected',payment_note=?,expires_at=? WHERE id=?",
                       (body.note,(now()+timedelta(minutes=30)).isoformat(timespec='seconds'),oid))
        else:
            if not body.checked_merchant_statement:
                fail('Verify the transaction in your merchant statement, or collect payment in person, first.')
            reference=body.reference.strip().upper()
            if len(reference)<4:
                fail('Enter the verified transaction or collection reference (at least 4 characters).')
            try:
                db.execute("""UPDATE orders SET payment_status='paid',verified_reference=?,payment_note=?,paid_at=?,
                    verification_source='manual_owner' WHERE id=?""",(reference,body.note,timestamp(),oid))
            except sqlite3.IntegrityError:
                fail('This verified transaction reference is already assigned to another order.',409)
        audit(db,business['id'],oid,'payment_'+body.decision,body.reference if body.decision=='confirm' else body.note)
        db.commit()
    return {'ok':True}


@app.get('/api/owner/orders/{oid}/receipt-image')
def receipt_image(oid: str,business=Depends(authenticated)):
    with connection() as db:
        order=db.execute('SELECT receipt_file FROM orders WHERE id=? AND business_id=?',(oid,business['id'])).fetchone()
        if not order or not order['receipt_file']:
            fail('No payment screenshot attached.',404)
        return FileResponse(DATA/'receipts'/order['receipt_file'],media_type='image/png')


@app.post('/api/owner/orders/{oid}/status')
def change_status(oid: str,body: StatusChange,business=Depends(authenticated)):
    transitions={'new':{'preparing','cancelled'},'preparing':{'ready','cancelled'},'ready':{'completed','cancelled'},'completed':set(),'cancelled':set()}
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        expire_orders(db)
        order=db.execute('SELECT * FROM orders WHERE id=? AND business_id=?',(oid,business['id'])).fetchone()
        if not order:
            fail('Order not found.',404)
        if body.status not in transitions[order['status']]:
            fail('This order cannot move to that status.',409)
        if body.status=='cancelled' and order['payment_status'] in ('paid','pending_review'):
            fail('Resolve the payment first. Paid orders need a separately managed refund; pending claims need review.',409)
        if body.status!='cancelled' and order['payment_method']=='duitnow' and order['payment_status']!='paid':
            fail('Verify the QR payment before preparing this order.',409)
        if body.status=='completed' and order['payment_status']!='paid':
            fail('Confirm payment collection before completing this order.',409)
        db.execute('UPDATE orders SET status=?,cancel_reason=? WHERE id=?',(body.status,'Cancelled by kitchen' if body.status=='cancelled' else '',oid))
        audit(db,business['id'],oid,'status_changed',body.status)
        db.commit()
    return {'ok':True}


@app.post('/api/public/feedback')
def feedback(body: Feedback,request: Request):
    rate_limit(request,'feedback',token_business(request))
    with connection() as db:
        order,biz=order_from_token(db,request)
        if order['status']!='completed':
            fail('Feedback opens after you collect your completed order.',409)
        if not db.execute('SELECT 1 FROM order_lines WHERE order_id=? AND item_id=?',(order['id'],body.item_id)).fetchone():
            fail('You can only review dishes in your own order.',403)
        db.execute('''INSERT INTO feedback(order_id,item_id,choice,comment,created_at) VALUES(?,?,?,?,?)
            ON CONFLICT(order_id,item_id) DO UPDATE SET choice=excluded.choice,comment=excluded.comment,created_at=excluded.created_at''',
            (order['id'],body.item_id,body.choice,body.comment,timestamp()))
        db.commit()
    return {'ok':True}


@app.get('/api/owner/export')
def export(date: str | None=None,business=Depends(authenticated)):
    day=check_day(date or today())
    stream=io.StringIO(newline='')
    writer=csv.writer(stream)
    writer.writerow(['Order','Menu date','Customer','Phone','Dish','Portions','Unit price MYR','Line value MYR','Order status','Payment status','Verification','Fulfilment','Delivery address'])
    def cell(value):
        value=str(value)
        return "'"+value if value.lstrip().startswith(('=','+','-','@')) or value.startswith(('\t','\r','\n')) else value
    with connection() as db:
        for r in db.execute('''SELECT o.code,o.date,o.customer_name,o.phone,o.fulfilment,o.delivery_address,l.name,l.quantity,l.unit_sen,
            o.status,o.payment_status,o.verification_source FROM orders o JOIN order_lines l ON l.order_id=o.id
            WHERE o.business_id=? AND o.date=? ORDER BY o.created_at DESC''',(business['id'],day)):
            writer.writerow([cell(x) for x in [r['code'],r['date'],r['customer_name'],r['phone'],r['name'],r['quantity'],
                f"{r['unit_sen']/100:.2f}",f"{r['unit_sen']*r['quantity']/100:.2f}",r['status'],r['payment_status'],r['verification_source'],
                r['fulfilment'],r['delivery_address']]])
    return Response('\ufeff'+stream.getvalue(),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename="kakiorder-orders-{day}.csv"'})


DEVICE_PREVIEW = ROOT/'dev'/'device-preview'


@app.get('/dev/iphone-17')
@app.get('/dev/iphone-17.js')
def device_frame(request: Request):
    if not DEVICE_FRAME or PRODUCTION:
        fail('Not found.',404)
    js = request.url.path.endswith('.js')
    return FileResponse(DEVICE_PREVIEW/('iphone-17.js' if js else 'iphone-17.html'),
                        media_type='text/javascript' if js else 'text/html',
                        headers={'Cache-Control':'no-store','X-Robots-Tag':'noindex'})


app.mount('/assets',StaticFiles(directory=ROOT/'static'),name='assets')
app.mount('/uploads',StaticFiles(directory=DATA/'uploads'),name='uploads')


@app.get('/')
@app.get('/order/{slug}')
def frontend(slug: str | None=None):
    return FileResponse(ROOT/'static'/'index.html')
