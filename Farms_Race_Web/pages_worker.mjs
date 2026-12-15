/*__CONFIG__*/
const getRoutes = new Set(['/api/state','/api/rules','/api/network','/api/health','/health']);
const postRoutes = new Set(['/api/join','/api/leave','/api/claim','/api/start','/api/reset','/api/takeover','/api/action','/api/randomize_map','/api/redesign_map','/api/turn_order','/api/battle_wait','/api/mutation_settings','/api/advanced_settings','/api/ai_difficulty','/api/player_trading','/api/victory_target']);
function jsonError(error,status=503) {
  return new Response(JSON.stringify({error,reconnecting:status===503}),{status,headers:{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','X-Farms-Proxy':'8.6',...(status===503?{'Retry-After':'5'}:{})}});
}
export default {async fetch(request,env) {
  const url=new URL(request.url), path=url.pathname;
  if (!path.startsWith('/api/') && path!=='/health') return env.ASSETS.fetch(request);
  if (url.origin!==PUBLIC_ORIGIN) return jsonError('Open the permanent game address.',403);
  const post=request.method==='POST';
  if (!(post?postRoutes.has(path):request.method==='GET'&&getRoutes.has(path))) return jsonError('Unknown route or method.',404);
  if (post && (request.headers.get('Origin')!==PUBLIC_ORIGIN || request.headers.get('Sec-Fetch-Site')==='cross-site')) return jsonError('Cross-origin request denied.',403);
  if (!UPSTREAM) return jsonError('The host is offline. Reconnecting automatically.');
  const headers=new Headers();
  for(const name of ['Cookie','Content-Type','Origin','Sec-Fetch-Site']) {
    const value=request.headers.get(name); if(value!==null) headers.set(name,value);
  }
  let body;
  if(post) {
    if((headers.get('Content-Type')||'').split(';')[0].trim().toLowerCase()!=='application/json') return jsonError('JSON required.',415);
    if(Number(request.headers.get('Content-Length')||0)>32768) return jsonError('Request too large.',413);
    // Read with an explicit cap even for chunked uploads.
    const reader=request.body?.getReader(); if(!reader) return jsonError('Missing request body.',400);
    const chunks=[]; let length=0;
    while(true){const {done,value}=await reader.read(); if(done)break; length+=value.byteLength;if(length>32768){await reader.cancel();return jsonError('Request too large.',413)}chunks.push(value)}
    body=new Uint8Array(length);let offset=0;for(const chunk of chunks){body.set(chunk,offset);offset+=chunk.byteLength}
  }
  const controller=new AbortController(), timeout=setTimeout(()=>controller.abort(),6500);
  try {
    // Fixed destination only; never follow redirects or accept a URL from clients.
    const upstream=await fetch(UPSTREAM+path,{method:request.method,headers,body,redirect:'manual',signal:controller.signal,cf:{cacheTtl:0,cacheEverything:false}});
    const type=upstream.headers.get('Content-Type')||'';
    if(upstream.status>=500||(upstream.status>=300&&upstream.status<400)|| (path!=='/health'&&!type.includes('application/json'))) return jsonError('Game backend unavailable. Reconnecting automatically.');
    const out=new Headers({'Content-Type':type||'text/plain','Cache-Control':'no-store, private','X-Farms-Proxy':'8.6','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"});
    const cookie=upstream.headers.get('Set-Cookie'); if(cookie)out.set('Set-Cookie',cookie);
    return new Response(upstream.body,{status:upstream.status,headers:out});
  } catch(e){return jsonError('Game backend unavailable. Reconnecting automatically.');}
  finally{clearTimeout(timeout)}
}};
