"""Browser UI + real FastAPI smoke test via an in-process transport bridge.
This tests the production API adapter, sessions, database writes and UI together.
The bridge replaces network transport only. It is NOT a deployed HTTPS test.
"""
import base64, json, os, shutil, sys, tempfile
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright, expect
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
TMP=tempfile.TemporaryDirectory(prefix='kakiorder-mobile-api-')
# New kitchens pre-order: a date closes the day before at 20:00. The menu two days ahead
# is therefore always still open, whatever time this test runs.
SERVICE_DAY=(datetime.now(ZoneInfo('Asia/Kuala_Lumpur')).date()+timedelta(days=2)).isoformat()
os.environ['KAKIORDER_DATA']=TMP.name
os.environ['DEMO_MODE']='0'
os.environ.pop('PUBLIC_BASE_URL',None);os.environ.pop('KAKIORDER_ENV',None)
from server.app import app
calls=[]
with TestClient(app) as client, sync_playwright() as p:
 def bridge(url,options):
  method=options.get('method','GET');headers=options.get('headers',{})
  r=client.request(method,url,headers=headers,content=options.get('body'))
  calls.append({'method':method,'path':url,'status':r.status_code})
  return {'status':r.status_code,'body':r.text,'contentType':r.headers.get('content-type','application/json')}
 assets={'/assets/'+f.name:'data:image/svg+xml;base64,'+base64.b64encode(f.read_bytes()).decode() for f in (ROOT/'static').glob('*.svg')}
 shim='''const ls={},ss={};for(const [key,d] of [['localStorage',ls],['sessionStorage',ss]])Object.defineProperty(window,key,{value:{getItem:k=>d[k]||null,setItem:(k,v)=>d[k]=v,removeItem:k=>delete d[k]}});window.fetch=async(url,options={})=>{const r=await window.testAPI(url,options);return new Response(r.body,{status:r.status,headers:{'content-type':r.contentType}});};'''
 js=shim+'window.KAKI_ASSETS='+json.dumps(assets)+';'+(ROOT/'static/api.js').read_text()+'\n'+(ROOT/'static/app.js').read_text()
 html='<!doctype html><html lang="en"><head><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><style>'+(ROOT/'static/app.css').read_text()+'</style></head><body><div id="app"></div><div id="toasts" aria-live="polite"></div><script>'+js.replace('</script','<\\/script')+'</script></body></html>'
 b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),headless=True)
 page=b.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
 page.set_default_timeout(8000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.expose_function('testAPI',bridge)
 page.set_content(html,wait_until='load')
 page.get_by_role('button',name='Create a business',exact=True).click()
 page.get_by_label('Your name',exact=True).fill('Nadia')
 page.get_by_label('Business name',exact=True).fill('Pocket Kitchen')
 page.get_by_label('Email address',exact=True).fill('owner@pocket-kitchen.test')
 page.get_by_label('Password',exact=True).fill('test-only-long-password-2026')
 page.get_by_role('button',name='Create my kitchen',exact=True).click()
 page.wait_for_selector('.home-metrics')
 page.locator('.bottom-nav').get_by_role('link',name='Menu',exact=True).click()
 page.get_by_label('Dashboard menu date',exact=True).fill(SERVICE_DAY)
 expect(page.get_by_text('Orders close',exact=False)).to_contain_text('8:00 pm')
 page.get_by_role('button',name='Add a dish',exact=True).click()
 page.get_by_label('Dish name',exact=True).fill('Nasi Lemak Pocket')
 page.get_by_label('Price (RM)',exact=True).fill('12.90')
 page.get_by_label('Total portions for this day',exact=True).fill('10')
 page.get_by_role('button',name='Add to menu',exact=True).click()
 page.get_by_role('button',name='Publish menu',exact=True).click()
 expect(page.get_by_role('button',name='Unpublish',exact=True)).to_be_visible()
 page.evaluate('location.hash="shop"')
 page.get_by_role('button',name='Add Nasi Lemak Pocket to order',exact=True).click()
 page.get_by_role('button',name='View your order',exact=True).click()
 page.get_by_role('button',name='Continue to checkout',exact=True).click()
 page.get_by_label('Your name',exact=True).fill('Mobile Customer')
 page.get_by_label('Mobile number',exact=True).fill('0123456789')
 page.locator('input[name=privacy]').check()
 page.get_by_role('button',name='Place order',exact=False).click()
 page.wait_for_selector('.receipt-main')
 token=page.evaluate('decodeURIComponent(location.hash.slice(9))')
 expect(page.get_by_text('RM 12.90 to pay at pickup.',exact=True)).to_be_visible()
 page.evaluate('location.hash="orders"')
 page.get_by_role('button',name='Start preparing',exact=True).click()
 page.get_by_role('button',name='Mark ready',exact=True).click()
 page.get_by_role('button',name='Review payment',exact=True).click()
 page.get_by_label('Verified transaction / collection reference',exact=True).fill('API-BRIDGE-001')
 page.locator('input[name=checked_merchant_statement]').check()
 page.get_by_role('button',name='Save payment review',exact=True).click()
 page.get_by_role('button',name='Complete order',exact=True).click()
 expect(page.locator('.tag.completed')).to_be_visible()
 page.evaluate('(t)=>location.hash="receipt="+encodeURIComponent(t)',token)
 page.get_by_label('Loved it',exact=True).check()
 page.get_by_label('Feedback on Nasi Lemak Pocket',exact=True).fill('Great mobile flow.')
 page.get_by_role('button',name='Send feedback',exact=True).click()
 expect(page.get_by_role('button',name='Update feedback',exact=True)).to_be_visible()
 receipt=client.get('/api/public/receipt',headers={'X-Kakiorder-Request':'1','X-Order-Token':token}).json()['order']
 assert receipt['payment_status']=='paid' and receipt['status']=='completed'
 assert 'verified_reference' not in receipt  # Private owner metadata is not exposed.
 state=client.get('/api/owner/state?date='+receipt['date'],headers={'X-Kakiorder-Request':'1'}).json()
 assert state['orders'][0]['verified_reference']=='API-BRIDGE-001'
 assert receipt['feedback'][0]['comment']=='Great mobile flow.'
 assert not errors,errors
 assert all(c['status']<400 or c['path'].startswith('/api/owner/state') and c['status']==401 for c in calls),calls
 out=ROOT.parent/'previews';out.mkdir(exist_ok=True)
 (out/'api-bridge-report.json').write_text(json.dumps({'result':'PASS','api_calls':calls,'javascript_errors':errors,'transport':'in-process FastAPI TestClient; not hosted network'},indent=2))
 print(f'PASS: production UI and API adapter -> {len(calls)} real FastAPI calls; registration, menu, checkout, manual payment, fulfilment and feedback persisted in SQLite; zero JS errors')
 b.close()
TMP.cleanup()
