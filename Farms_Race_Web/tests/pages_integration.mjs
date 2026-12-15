import assert from 'node:assert/strict';
import first from './first.mjs';
import second from './second.mjs';
import offline from './offline.mjs';
const [local,origin,hostCode]=process.argv.slice(2), real=globalThis.fetch;
let live=first, fail=false, calls=0;
globalThis.fetch=async (url,options)=>{
  calls++;
  assert.ok(/^https:\/\/(first|second)\.trycloudflare\.com\//.test(url));
  assert.equal(options.redirect,'manual');
  if(fail) return new Response('<html>Error 1033</html>',{status:530,headers:{'Content-Type':'text/html'}});
  return real(local+new URL(url).pathname,options);
};
const req=async(path,data,cookie,source=origin)=>{
  const headers={};if(cookie)headers.Cookie=cookie;
  if(data!==undefined){headers.Origin=source;headers['Content-Type']='application/json'}
  const response=await live.fetch(new Request(origin+'/api/'+path,{method:data===undefined?'GET':'POST',headers,body:data===undefined?undefined:JSON.stringify(data)}),{});
  assert.match(response.headers.get('Cache-Control'),/no-store/);
  return [response,await response.json()];
};
const cookie=r=>r.headers.get('Set-Cookie').split(';')[0];
let [hr,h]=await req('join',{name:'Host',password:'private-room-password',host_code:hostCode});
assert.equal(hr.status,200); assert.equal(h.host,true); assert.match(hr.headers.get('Set-Cookie'),/HttpOnly; SameSite=Strict; Secure/);
let [gr,g]=await req('join',{name:'Guest',password:'private-room-password'});
assert.equal(g.host,false);const hc=cookie(hr),gc=cookie(gr);
await req('claim',{species:'Cows'},hc);await req('claim',{species:'Sheep'},gc);
for(const [path,data] of [['advanced_settings',{enabled:true}],['victory_target',{target_vp:20}],['ai_difficulty',{difficulty:'hard'}],['player_trading',{enabled:true}],['battle_wait',{mode:'passive'}],['mutation_settings',{enabled:false,count:2,allow_duplicates:false,double_switch:false}],['redesign_map',{}]]) {
  const [response]=await req(path,data,hc);assert.equal(response.status,200,path);
}
let [sr,s]=await req('start',{},hc);assert.equal(sr.status,200); assert.ok(s.game);assert.equal(s.game.player_trading,true);assert.equal(s.game.target_vp,20);
const before=s.game;let n=calls;
let [bad]=await req('reset',{},hc,'https://evil.test');assert.equal(bad.status,403);assert.equal(calls,n);
fail=true;let [down,d]=await req('state',undefined,gc);assert.equal(down.status,503);assert.equal(d.reconnecting,true);assert.equal(down.headers.get('Location'),null);
fail=false;live=offline;let [empty]=await req('state',undefined,gc);assert.equal(empty.status,503);
live=second;let [ok,g2]=await req('state',undefined,gc);assert.equal(ok.status,200);assert.equal(g2.me,1);assert.equal(g2.joined,true);assert.equal(g2.instance,s.instance);assert.equal(g2.game.turn,before.turn);
let [host,h2]=await req('state',undefined,hc);assert.equal(host.status,200);assert.equal(h2.host,true);assert.deepEqual(h2.game,before);
let [anon,a]=await req('state');assert.equal(anon.status,200);assert.equal(a.game,null);
let [leave,remaining]=await req('leave',{},gc);assert.equal(leave.status,200);assert.equal(remaining.me,1);
console.log('Two same-origin sessions recovered without signing in or changing page URL.');
