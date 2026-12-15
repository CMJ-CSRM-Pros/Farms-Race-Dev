import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';

function loadBattle() {
  const handlers = {};
  const elements = new Map();
  const element = id => {
    if (!elements.has(id)) elements.set(id, {
      addEventListener(type, handler) { handlers[`${id}:${type}`] = handler; },
      querySelector() { return {focus() {}}; },
      showModal() { this.open = true; },
      close() { this.open = false; },
    });
    return elements.get(id);
  };
  const document = {querySelector: element, addEventListener(type, handler) { handlers[`document:${type}`] = handler; }};
  const source = readFileSync(new URL('../web/app.js', import.meta.url), 'utf8');
  const context = {document, location: {hostname: 'localhost'}, window: {addEventListener(type, handler) { handlers[`window:${type}`] = handler; }}, MutationObserver: class {observe() {}}, console};
  runInNewContext(source.replace(/\npoll\(\);\s*$/, ''), context);
  return {context, handlers, run: code => runInNewContext(code, context)};
}

test('mutation selection displays the offered cards and descriptions to the chooser', () => {
  const {run} = loadBattle();
  run(`rules={mutations:{Lucky:'Choose resources.',Flying:'Move freely.',Zombie:'Return herds.'}};
    state={me:0,host:false,game:{mutation_count:2,allow_duplicate_mutations:false,status:'Choose mutations.',
      players:[{species:'Cows'},{species:'Sheep'}],setup:{stage:'mutation_choose',current:0,mutation_offer:['Lucky','Flying','Zombie']}}};
    renderSetup()`);
  assert.match(run('app.innerHTML'), /Choose exactly 2 of these 3/);
  assert.match(run('app.innerHTML'), /Choose resources/);
  assert.equal((run('app.innerHTML').match(/type="checkbox"/g)||[]).length,3);
  run('state.me=1;state.game.setup.mutation_offer=null;renderSetup()');
  assert.match(run('app.innerHTML'), /Waiting for Cows/);
  assert.doesNotMatch(run('app.innerHTML'), /Choose resources/);
  run("state.me=0;state.game.mutation_count=1;state.game.setup.mutation_offer=['Lucky','Flying'];renderSetup()");
  assert.equal((run('app.innerHTML').match(/type="radio"/g)||[]).length,2);
});

test('trade controls exclude opted-out factions without pausing the turn', () => {
  const {run} = loadBattle();
  run(`state={me:1,game:{current:0,player_trading:true,trade_pending:false,players:[
    {species:'Cows',trading_enabled:true},
    {species:'Sheep',trading_enabled:true,resources:{}},
    {species:'Pigs',trading_enabled:false},
    {species:'Chickens',trading_enabled:true}
  ]}}; modal=(title,html)=>{globalThis.tradeHtml=html}`);
  assert.match(run('tradeSection(state.game,state.game.players[1])'), /Propose trade/);
  run('tradeModal()');
  assert.match(run('tradeHtml'), /Chickens/);
  assert.doesNotMatch(run('tradeHtml'), /Pigs/);
  assert.doesNotMatch(run('tradeHtml'), /turn pauses/);
  run('state.game.players[1].trading_enabled=false');
  assert.match(run('tradeSection(state.game,state.game.players[1])'), /Enable trades/);
  assert.doesNotMatch(run('tradeSection(state.game,state.game.players[1])'), /Propose trade/);
});

test('mouse and touch drags pan without treating a small movement as a drag', () => {
  const {run, handlers} = loadBattle();
  run(`document.querySelector('#board').clientWidth=730;
    document.querySelector('#board').clientHeight=440;
    document.querySelector('#boardwrap').setPointerCapture=()=>{};
    renderBoard=()=>{}; zoom=1`);
  const down = pointerType => handlers['document:pointerdown']({
    target:{closest:()=>true},button:0,pointerId:1,clientX:100,clientY:100,pointerType
  });
  down('mouse');
  handlers['window:pointermove']({pointerId:1,clientX:103,clientY:102});
  handlers['window:pointerup']({pointerId:1});
  assert.equal(run('suppressBoardClick'), false);
  down('touch');
  handlers['window:pointermove']({pointerId:1,clientX:120,clientY:110});
  handlers['window:pointerup']({pointerId:1});
  assert.equal(run('panX'), -20);
  assert.equal(run('panY'), -10);
  assert.equal(run('suppressBoardClick'), true);
});

test('victory target selector offers 10 through 20 and reflects host setting', () => {
  const {run} = loadBattle();
  run('state={host:true,target_vp:15}');
  const html=run('victorySettings()');
  assert.equal((html.match(/<option /g) || []).length,11);
  for(let n=10;n<=20;n++) assert.match(html,new RegExp(`value="${n}"`));
  assert.match(html,/value="15" selected/);
  assert.doesNotMatch(html,/<select[^>]*disabled/);
  run('state.host=false');
  assert.match(run('victorySettings()'),/<select[^>]*disabled/);
});

test('faction progress reflects the configured victory target', () => {
  const {run} = loadBattle();
  run(`state={me:0}; var player={species:'Cows',name:'Host',vp:10}; var game={target_vp:20,turn_order:[0],current:0}`);
  assert.match(run('playerCard(player,0,game,0)'),/width:50%/);
  run('game.target_vp=10');
  assert.match(run('playerCard(player,0,game,0)'),/width:100%/);
});

test('nuclear results show before and after with response choices', () => {
  const {run} = loadBattle();
  run(`state={me:1,game:{
    players:[{species:'Cows'},{species:'Sheep',resources:{},nukes:0}],
    event:{kind:'retaliate',idx:1,attacker:0,region:'1,0',targets:[]},
    nuke_reports:[{id:7,attacker:0,victim:1,pocket:false,blocked:false,region:'1,0',
      terrain:'Hills',resource:'Brick',before:{healthy:{1:2},injured:{1:1},humans:null},
      after:{healthy:{},injured:{1:2},humans:null}}]
  }}; syncNuclear()`);
  const html = run('nuclearBody.innerHTML');
  assert.match(html, /Before strike/);
  assert.match(html, /After strike/);
  assert.equal((html.match(/Sheep herd · healthy/g) || []).length, 2);
  assert.equal((html.match(/Sheep herd · injured/g) || []).length, 3);
  assert.match(html, /Choose retaliation/);
  assert.match(html, /Accept strike · no retaliation/);
  run(`state.game.nuke_reports[0].victim=0; syncNuclear(true)`);
  assert.match(run('nuclearBody.innerHTML'), /Dismiss results/);
  assert.doesNotMatch(run('nuclearBody.innerHTML'), /Choose retaliation/);
});

test('battle map includes only target and origins in board positions', () => {
  const {run} = loadBattle();
  const html = run(`battleScene({
    origins: ['0,0', '1,-1'],
    properties: [
      {id:'1,0', q:1, r:0, target:true, owner:1, resource:'Wheat'},
      {id:'0,0', q:0, r:0, owner:0, resource:'Wood'},
      {id:'1,-1', q:1, r:-1, owner:0, resource:'Brick'},
      {id:'2,0', q:2, r:0, owner:1, resource:'Wheat'}
    ]
  })`);
  assert.equal((html.match(/data-battle-property=/g) || []).length, 3);
  assert.doesNotMatch(html, /data-battle-property="2,0"/);
  const centers = [...html.matchAll(/data-battle-property="([^"]+)"[\s\S]*?<image[^>]* x="([^"]+)" y="([^"]+)"/g)]
    .map(([,id,x,y]) => ({id, x:Number(x)+53, y:Number(y)+53}));
  const target = centers.find(x => x.id === '1,0');
  const left = centers.find(x => x.id === '0,0');
  const upper = centers.find(x => x.id === '1,-1');
  assert.ok(Math.abs(left.x - target.x + Math.sqrt(3) * 53) < 0.001);
  assert.equal(left.y, target.y);
  assert.ok(Math.abs(upper.x - target.x + Math.sqrt(3) * 53 / 2) < 0.001);
  assert.equal(upper.y - target.y, -79.5);
});

test('damage allocation is capped and can be revised before applying', () => {
  const {run, handlers} = loadBattle();
  run(`state={me:0,game:{event:{damage:2}}}; battleDraft={damage:{}}; syncBattle=()=>{}`);
  const click = (key, disabled = false) => handlers['#battlemodal:click']({
    target: {closest: selector => selector === '[data-damage-unit]' ? {dataset:{damageUnit:key},disabled} : null}
  });
  click('h0');
  click('h1');
  assert.equal(run('battleDamageTotal()'), 2);
  assert.match(run("battleFigure('healthy',0,'h2',true)"), /disabled/);
  click('h2', true);
  assert.equal(run('battleDamageTotal()'), 2);
  click('h1');
  assert.equal(run('battleDamageTotal()'), 1);
  click('h0');
  assert.equal(run('battleDraft.damage.h0'), 2);
  assert.equal(run('battleDamageTotal()'), 2);
  click('h0');
  assert.equal(run('battleDamageTotal()'), 0);
  run('state.game.event.damage=1');
  click('h0');
  click('h0');
  assert.equal(run('battleDamageTotal()'), 0);
  click('i0');
  assert.equal(run('battleDraft.damage.i0'), 1);
  click('i0');
  assert.equal(run('battleDamageTotal()'), 0);
});

test('battle figures use active faction identities instead of fixed indices', () => {
  const {run} = loadBattle();
  run(`state={me:0,game:{players:[{species:'Pigs'},{species:'Chickens'}],event:{damage:1}}}; battleDraft={damage:{}}`);
  assert.match(run("battleFigure('healthy',0,'h0',true)"), /Pigs herd/);
  assert.match(run("battleFigure('healthy',1,'h0',false)"), /animal_chickens/);
  assert.equal(run('factionColor(0)'), '#f598bd');
});
