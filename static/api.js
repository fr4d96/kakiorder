/* No third-party scripts or remotely hosted QR generators. */
window.KakiAPI = window.KAKI_DEMO ? window.KakiDemoAPI : (() => {
  async function request(path, method='GET', data, extras={}) {
    const headers = { 'X-Kakiorder-Request': '1', ...extras };
    const options = { method, headers, credentials:'same-origin' };
    if (data !== undefined) {
      headers['Content-Type'] = 'application/json';
      options.body = JSON.stringify(data);
    }
    let response;
    try { response = await fetch('/api'+path, options); }
    catch { throw new Error('Could not reach the kitchen. Check your connection and try again.'); }
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      const error = new Error(Array.isArray(body.detail) ? body.detail.map(x=>`${x.loc?.at(-1)||'Field'}: ${x.msg}`).join('. ') : (body.detail || 'Something went wrong. Please try again.'));
      error.status=response.status;
      throw error;
    }
    return body;
  }
  return {
    config:()=>request('/config'),
    login:body=>request('/auth/login','POST',body),
    register:body=>request('/auth/register','POST',body),
    demo:()=>request('/auth/demo','POST',{}),
    logout:()=>request('/auth/logout','POST',{}),
    state:date=>request('/owner/state?date='+encodeURIComponent(date)),
    settings:body=>request('/owner/settings','PUT',body),
    image:data=>request('/owner/image','POST',{data}),
    saveItem:(id,body)=>request('/owner/items'+(id?'/'+encodeURIComponent(id):''),id?'PUT':'POST',body),
    menu:body=>request('/owner/menu','PUT',body),
    copyMenu:body=>request('/owner/menu/copy','POST',body),
    importMenu:body=>request('/owner/menu/import','POST',body),
    qr:()=>'/api/owner/qr',
    store:(slug,date)=>request('/public/store/'+encodeURIComponent(slug)+'?date='+encodeURIComponent(date)),
    checkout:(slug,body,key)=>request('/public/store/'+encodeURIComponent(slug)+'/orders','POST',body,{'Idempotency-Key':key}),
    receipt:token=>request('/public/receipt','GET',undefined,{'X-Order-Token':token}),
    claim:(token,body)=>request('/public/payment-claim','POST',body,{'X-Order-Token':token}),
    payment:(id,body)=>request('/owner/orders/'+encodeURIComponent(id)+'/payment','POST',body),
    status:(id,status)=>request('/owner/orders/'+encodeURIComponent(id)+'/status','POST',{status}),
    feedback:(token,body)=>request('/public/feedback','POST',body,{'X-Order-Token':token}),
    receiptImage:id=>'/api/owner/orders/'+encodeURIComponent(id)+'/receipt-image',
    export:date=>{ location.href='/api/owner/export?date='+encodeURIComponent(date); }
  };
})();
