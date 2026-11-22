"""Build a self-contained, offline preview from an isolated, synthetic demo database."""
import base64
import io
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
temp=tempfile.TemporaryDirectory(prefix='kakiorder-preview-')
os.environ['KAKIORDER_DATA']=temp.name
from server.core import init_db,connection,today,owner_business,order_data
from server.seed import seed_demo
import qrcode
init_db()
seed_demo()
with connection() as db:
    seed={'today':today(),'business':owner_business(db.execute('SELECT * FROM businesses').fetchone()),
          'menus':[dict(x) for x in db.execute('SELECT * FROM menu_days')],
          'items':[dict(x) for x in db.execute('SELECT * FROM menu_items')],
          'orders':[order_data(db,x,True) for x in db.execute('SELECT * FROM orders')]}
for o in seed['orders']:
    o['receipt_file']=''
assets={}
for path in (ROOT/'static').glob('*.svg'):
    assets['/assets/'+path.name]='data:image/svg+xml;base64,'+base64.b64encode(path.read_bytes()).decode()
buf=io.BytesIO()
qrcode.make('http://localhost:8000/order/dapur-kita',box_size=10,border=4).save(buf,format='PNG')
qr='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()
boot='window.KAKI_DEMO=true;window.KAKI_SEED='+json.dumps(seed,separators=(',',':'))+';window.KAKI_ASSETS='+json.dumps(assets)+';window.KAKI_QR='+json.dumps(qr)+';'
js='\n'.join((ROOT/'static'/p).read_text() for p in ['demo.js','api.js','app.js'])
css=(ROOT/'static/app.css').read_text()
html='''<!doctype html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#204f3b"><title>kakiorder - Mobile-first demo</title><link rel="icon" href="'''+assets['/assets/favicon.svg']+'''"><style>'''+css+'''</style></head><body><div id="app"><div class="boot"><h1>kakiorder</h1><p>Getting your sample kitchen ready...</p></div></div><div id="toasts" aria-live="polite" aria-atomic="true"></div><script>'''+(boot+'\n'+js).replace('</script',r'<\/script')+'''</script></body></html>'''
path=ROOT.parent/'kakiorder-demo.html'
path.write_text(html)
print(f'Created {path} ({path.stat().st_size:,} bytes)')
temp.cleanup()
