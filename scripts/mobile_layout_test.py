"""Exercise the mobile-first UI across phone, tablet and desktop viewport widths.
No browser network navigation is required; test-only storage/crypto shims support
an opaque about:blank origin. Production code receives none of these shims.
"""
import hashlib, json, os, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT.parent/'previews';OUT.mkdir(exist_ok=True)
SHIM='''<script>const ls={},ss={};for(const [key,d] of [['localStorage',ls],['sessionStorage',ss]])Object.defineProperty(window,key,{value:{getItem:k=>d[k]||null,setItem:(k,v)=>d[k]=v,removeItem:k=>delete d[k]}});if(!crypto.subtle)Object.defineProperty(crypto,'subtle',{value:{digest:async(_,data)=>new Uint8Array(await window.testDigest(Array.from(new Uint8Array(data)))).buffer}});</script>'''
ROUTES=['overview','orders','menu','payments','insights','settings','more','shop']
WIDTHS=[320,360,375,390,430,600,768,900,1024,1440]
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),headless=True)
 page=b.new_page(viewport={'width':390,'height':844},device_scale_factor=1)
 page.set_default_timeout(7000)
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.expose_function('testDigest',lambda data:list(hashlib.sha256(bytes(data)).digest()))
 page.set_content((ROOT.parent/'kakiorder-demo.html').read_text().replace('<script>',SHIM+'<script>',1),wait_until='load')
 page.wait_for_selector('.home-metrics')
 report=[]
 for w in WIDTHS:
  page.set_viewport_size({'width':w,'height':844 if w<900 else 1000})
  for route in ROUTES:
   page.evaluate('(r)=>location.hash=r',route);page.wait_for_timeout(70)
   assert page.locator('h1').count()==1,(w,route,'one page title required')
   assert not page.evaluate('document.documentElement.scrollWidth>innerWidth+1'),(w,route,'page overflows horizontally')
   if w<900 and route!='shop':
    assert page.get_by_role('navigation',name='Owner navigation',exact=True).is_visible()
    assert page.get_by_role('navigation',name='Desktop owner navigation',exact=True).is_hidden()
   if w>=900 and route!='shop':assert page.locator('.bottom-nav').is_hidden()
   if route in ('orders','payments'):assert page.locator('table').count()==0,'no scroll-dependent data tables'
   if w==390:
    page.screenshot(path=str(OUT/f'{route}-390.png'),full_page=route not in ('orders','payments'))
    page.screenshot(path=str(OUT/f'{route}-390-viewport.png'),full_page=False)
   if w==1440 and route in ('overview','shop'):page.screenshot(path=str(OUT/f'{route}-1440.png'),full_page=True)
   report.append({'width':w,'route':route,'horizontal_overflow':False})
  print(f'{w}px: all 8 screens passed')
 # The compact phone layout must expose the first add button without a long scroll.
 page.set_viewport_size({'width':390,'height':844});page.evaluate('location.hash="shop"');page.wait_for_selector('.shop-food')
 add=page.get_by_role('button',name='Add Nasi Lemak Ayam to order',exact=True).bounding_box()
 assert add['y']+add['height']<=844,('first dish action below initial viewport',add)
 # A merchant description may be up to 250 characters. It must not push the menu down:
 # the phone hero tagline is clamped to two lines whatever the platform font is.
 hero=page.evaluate('''()=>{const p=document.querySelector('.shop-hero p');p.textContent='Home-cooked Malaysian favourites made fresh every morning. '.repeat(5).slice(0,250);
  const lh=parseFloat(getComputedStyle(p).lineHeight);return {h:p.getBoundingClientRect().height,lh}}''')
 assert hero['h']<=2*hero['lh']+1,('long description not clamped to two lines',hero)
 moved=page.get_by_role('button',name='Add Nasi Lemak Ayam to order',exact=True).bounding_box()
 assert abs(moved['y']-add['y'])<=1,('long description moved the first dish',add,moved)
 # Include form/dialog and cart fit at the narrowest supported width.
 page.set_viewport_size({'width':320,'height':740})
 page.get_by_role('button',name='Add Nasi Lemak Ayam to order',exact=True).click()
 page.get_by_role('button',name='View your order',exact=True).click()
 assert page.locator('dialog').is_visible()
 for sel in ['.modal-foot','.modal-head','dialog']:
  box=page.locator(sel).bounding_box();assert box['x']>=-1 and box['x']+box['width']<=321,(sel,box)
 page.get_by_role('button',name='Continue to checkout',exact=True).click()
 assert page.locator('dialog').is_visible()
 assert not page.locator('dialog').evaluate('(d)=>d.scrollWidth>d.clientWidth+1')
 assert page.locator('.modal-foot').bounding_box()['y']+page.locator('.modal-foot').bounding_box()['height']<=741
 page.screenshot(path=str(OUT/'checkout-320.png'),full_page=False)
 page.get_by_label('Your name',exact=True).fill('Keyboard test')
 page.set_viewport_size({'width':320,'height':450})
 assert page.locator('.modal-foot').bounding_box()['y']+page.locator('.modal-foot').bounding_box()['height']<=451
 page.keyboard.press('Escape');assert page.locator('dialog').count()==0
 # Validate phone-sized tap controls, not decorative elements.
 page.set_viewport_size({'width':390,'height':844});page.evaluate('location.hash="orders"');page.wait_for_selector('.order-card')
 violations=page.locator('button:not(:disabled),.bottom-nav a').evaluate_all('els=>els.filter(e=>e.getBoundingClientRect().width>0).map(e=>({text:e.textContent.trim(),h:e.getBoundingClientRect().height,w:e.getBoundingClientRect().width})).filter(x=>x.h<43||x.w<43)')
 assert not violations,violations
 assert errors==[],errors
 (OUT/'layout-report.json').write_text(json.dumps({'screen_checks':report,'javascript_errors':errors,'dialog_320px':True,'reduced_height_450px':True,'orders_tap_targets':True},indent=2))
 print(f'PASS: {len(report)} screen/width combinations, 320px dialogs, reduced-height sheet, phone order targets, zero JS errors')
 b.close()
