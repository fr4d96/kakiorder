"""Storage, validation and business rules for kakiorder. All amounts are integer sen."""
import base64
import hashlib
import hmac
import io
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date as Date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get('KAKIORDER_DATA', ROOT / 'data')).resolve()
DATA.mkdir(parents=True, exist_ok=True, mode=0o700)
(DATA / 'uploads').mkdir(exist_ok=True)
(DATA / 'receipts').mkdir(exist_ok=True, mode=0o700)
DB_PATH = DATA / 'kakiorder.sqlite3'
MY = ZoneInfo('Asia/Kuala_Lumpur')
SECRET_FILE = DATA / '.secret'
if not SECRET_FILE.exists():
    try:
        fd = os.open(SECRET_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'wb') as f:
            f.write(secrets.token_bytes(32))
    except FileExistsError:
        pass
SECRET = SECRET_FILE.read_bytes()


def now():
    return datetime.now(MY)


def today():
    return now().date().isoformat()


def timestamp():
    return now().isoformat(timespec='seconds')


@contextmanager
def connection():
    db = sqlite3.connect(DB_PATH, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA busy_timeout=15000')
    try:
        yield db
    finally:
        db.close()


def init_db():
    with connection() as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript('''
        CREATE TABLE IF NOT EXISTS businesses (
            id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
            owner_name TEXT NOT NULL, name TEXT NOT NULL, slug TEXT UNIQUE NOT NULL,
            description TEXT NOT NULL DEFAULT 'Freshly made, just for you.',
            address TEXT NOT NULL DEFAULT '', pickup_info TEXT NOT NULL DEFAULT 'Collect at our counter.',
            merchant_name TEXT NOT NULL DEFAULT '', payment_qr TEXT NOT NULL DEFAULT '',
            accepting_orders INTEGER NOT NULL DEFAULT 1, allow_pickup_payment INTEGER NOT NULL DEFAULT 1,
            is_demo INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY, business_id TEXT NOT NULL REFERENCES businesses(id),
            expires_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS menu_days (
            business_id TEXT NOT NULL REFERENCES businesses(id), date TEXT NOT NULL,
            published INTEGER NOT NULL DEFAULT 0, cutoff TEXT NOT NULL DEFAULT '23:59',
            PRIMARY KEY (business_id, date)
        );
        CREATE TABLE IF NOT EXISTS menu_items (
            id TEXT PRIMARY KEY, business_id TEXT NOT NULL REFERENCES businesses(id),
            date TEXT NOT NULL, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT 'Mains', price_sen INTEGER NOT NULL CHECK(price_sen>0),
            stock INTEGER NOT NULL CHECK(stock>=0), available INTEGER NOT NULL DEFAULT 1,
            image TEXT NOT NULL DEFAULT '/assets/food-nasi.svg',
            FOREIGN KEY (business_id, date) REFERENCES menu_days(business_id,date)
        );
        CREATE TABLE IF NOT EXISTS orders (
            id TEXT PRIMARY KEY, code TEXT NOT NULL UNIQUE, business_id TEXT NOT NULL REFERENCES businesses(id),
            date TEXT NOT NULL, customer_name TEXT NOT NULL, phone TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '', amount_sen INTEGER NOT NULL CHECK(amount_sen>0),
            status TEXT NOT NULL DEFAULT 'new' CHECK(status IN ('new','preparing','ready','completed','cancelled')),
            payment_method TEXT NOT NULL CHECK(payment_method IN ('duitnow','pickup')),
            payment_status TEXT NOT NULL DEFAULT 'unpaid' CHECK(payment_status IN ('unpaid','pending_review','paid','rejected')),
            payment_reference TEXT NOT NULL DEFAULT '', verified_reference TEXT,
            receipt_file TEXT NOT NULL DEFAULT '', verification_source TEXT NOT NULL DEFAULT '',
            payment_note TEXT NOT NULL DEFAULT '', paid_at TEXT,
            cancel_reason TEXT NOT NULL DEFAULT '', payment_qr_snapshot TEXT NOT NULL DEFAULT '',
            merchant_name_snapshot TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, expires_at TEXT
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_verified_reference ON orders(business_id,verified_reference)
            WHERE verified_reference IS NOT NULL;
        CREATE INDEX IF NOT EXISTS idx_orders_date ON orders(business_id,date);
        CREATE TABLE IF NOT EXISTS order_lines (
            id INTEGER PRIMARY KEY AUTOINCREMENT, order_id TEXT NOT NULL REFERENCES orders(id),
            item_id TEXT NOT NULL REFERENCES menu_items(id), name TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity>0), unit_sen INTEGER NOT NULL CHECK(unit_sen>0),
            UNIQUE(order_id,item_id)
        );
        CREATE TABLE IF NOT EXISTS feedback (
            order_id TEXT NOT NULL REFERENCES orders(id), item_id TEXT NOT NULL REFERENCES menu_items(id),
            choice TEXT NOT NULL CHECK(choice IN ('like','dislike')), comment TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, PRIMARY KEY(order_id,item_id)
        );
        CREATE TABLE IF NOT EXISTS idempotency (
            business_id TEXT NOT NULL, key TEXT NOT NULL, request_hash TEXT NOT NULL,
            order_id TEXT NOT NULL REFERENCES orders(id), created_at TEXT NOT NULL,
            PRIMARY KEY(business_id,key)
        );
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT, business_id TEXT NOT NULL, order_id TEXT,
            action TEXT NOT NULL, details TEXT NOT NULL, created_at TEXT NOT NULL
        );
        ''')
        migrate(db)
        db.commit()


# Columns added after the first release. Additive only: ALTER TABLE ADD COLUMN never
# rewrites existing rows, and each column is added once, so this is safe to rerun.
ADDED_COLUMNS = {
    'businesses': [
        ('allow_delivery', "INTEGER NOT NULL DEFAULT 0"),
        ('delivery_info', "TEXT NOT NULL DEFAULT ''"),
        # Default deadline for new menu dates: pre-order kitchens close the evening before.
        ('default_cutoff', "TEXT NOT NULL DEFAULT '20:00'"),
        ('default_cutoff_days_before', "INTEGER NOT NULL DEFAULT 1 CHECK(default_cutoff_days_before BETWEEN 0 AND 7)"),
        # When food arrives or can be collected on the menu date (shown to customers).
        ('service_start', "TEXT NOT NULL DEFAULT '11:00'"),
        ('service_end', "TEXT NOT NULL DEFAULT '13:00'"),
    ],
    'menu_days': [
        ('cutoff_days_before', "INTEGER NOT NULL DEFAULT 0 CHECK(cutoff_days_before BETWEEN 0 AND 7)"),
    ],
    'orders': [
        ('fulfilment', "TEXT NOT NULL DEFAULT 'pickup' CHECK(fulfilment IN ('pickup','delivery'))"),
        ('delivery_address', "TEXT NOT NULL DEFAULT ''"),
    ],
}


def migrate(db):
    for table, columns in ADDED_COLUMNS.items():
        existing = {row[1] for row in db.execute(f'PRAGMA table_info({table})')}
        for name, declaration in columns:
            if name not in existing:
                db.execute(f'ALTER TABLE {table} ADD COLUMN {name} {declaration}')


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=1, maxmem=67108864)
    return salt.hex() + ':' + digest.hex()


def check_password(password, stored):
    try:
        salt, expected = stored.split(':')
        actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=32768, r=8, p=1, maxmem=67108864)
        return hmac.compare_digest(actual, bytes.fromhex(expected))
    except (ValueError, TypeError):
        return False


def receipt_token(order_id):
    signature = hmac.new(SECRET, ('order:' + order_id).encode(), hashlib.sha256).hexdigest()
    return order_id + '.' + signature


def token_order_id(token):
    if not isinstance(token, str) or len(token) > 120 or '.' not in token:
        return None
    order_id = token.split('.')[0]
    return order_id if hmac.compare_digest(receipt_token(order_id), token) else None


def public_business(row):
    keys = ('id', 'name', 'slug', 'description', 'address', 'pickup_info', 'merchant_name',
            'payment_qr', 'accepting_orders', 'allow_pickup_payment', 'allow_delivery', 'delivery_info',
            'service_start', 'service_end', 'is_demo')
    return {k: row[k] for k in keys}


def owner_business(row):
    result = public_business(row)
    result.update(email=row['email'], owner_name=row['owner_name'],
                  default_cutoff=row['default_cutoff'], default_cutoff_days_before=row['default_cutoff_days_before'])
    return result


def order_deadline(day, cutoff, days_before):
    """Last minute to order for a menu date, in Malaysia time: `days_before` days earlier at
    `cutoff`. Day-before 20:00 for Monday's menu is Sunday 20:00."""
    deadline_day = Date.fromisoformat(day) - timedelta(days=days_before)
    return f'{deadline_day.isoformat()}T{cutoff}:00+08:00'


def ordering_open(day, cutoff, days_before):
    # Minute precision, inclusive: orders placed during the cutoff minute are accepted.
    return now().strftime('%Y-%m-%dT%H:%M') <= order_deadline(day, cutoff, days_before)[:16]


def expire_orders(db):
    """Only unclaimed QR orders expire. Never expire a claimed or confirmed payment."""
    db.execute("""UPDATE orders SET status='cancelled', cancel_reason='Payment reservation expired'
        WHERE payment_method='duitnow' AND payment_status IN ('unpaid','rejected')
        AND status='new' AND expires_at IS NOT NULL AND expires_at < ?""", (timestamp(),))


def menu_items(db, bid, day):
    return [dict(r) for r in db.execute('''
        SELECT m.*, COALESCE((SELECT SUM(l.quantity) FROM order_lines l JOIN orders o ON o.id=l.order_id
          WHERE l.item_id=m.id AND o.status!='cancelled'),0) AS ordered
        FROM menu_items m WHERE m.business_id=? AND m.date=? ORDER BY m.rowid
    ''', (bid, day)).fetchall()]


def order_data(db, row, private=False):
    data = dict(row)
    data['items'] = [dict(r) for r in db.execute('SELECT item_id,name,quantity,unit_sen FROM order_lines WHERE order_id=?', (row['id'],))]
    data['feedback'] = [dict(r) for r in db.execute('SELECT item_id,choice,comment FROM feedback WHERE order_id=?', (row['id'],))]
    data['portions'] = sum(x['quantity'] for x in data['items'])
    data['has_receipt'] = bool(data.pop('receipt_file', ''))
    if not private:
        data.pop('verified_reference', None)
    return data


def audit(db, bid, oid, action, details=''):
    db.execute('INSERT INTO audit_log(business_id,order_id,action,details,created_at) VALUES(?,?,?,?,?)',
               (bid, oid, action, details, timestamp()))


def save_image(data_url, private=False):
    """Decode and re-encode raster images. SVG/HTML and oversized images are rejected."""
    from PIL import Image, UnidentifiedImageError
    if not isinstance(data_url, str) or not data_url.startswith(('data:image/png;base64,', 'data:image/jpeg;base64,', 'data:image/webp;base64,')):
        raise ValueError('Use a PNG, JPG or WebP image.')
    try:
        raw = base64.b64decode(data_url.split(',', 1)[1], validate=True)
        if len(raw) > 3 * 1024 * 1024:
            raise ValueError('Image must be smaller than 3 MB.')
        with Image.open(io.BytesIO(raw)) as image:
            if image.width > 5000 or image.height > 5000 or image.width * image.height > 16000000:
                raise ValueError('Image dimensions are too large (maximum 16 megapixels).')
            if image.format not in ('PNG', 'JPEG', 'WEBP'):
                raise ValueError('Unsupported image format.')
            image.load()
            image = image.convert('RGB')
            image.thumbnail((1800, 1800))
            filename = secrets.token_hex(16) + '.png'
            folder = 'receipts' if private else 'uploads'
            image.save(DATA / folder / filename, 'PNG', optimize=True)
        return filename if private else '/uploads/' + filename
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, base64.binascii.Error) as exc:
        raise ValueError('This image could not be read. Use a PNG, JPG or WebP.') from exc
