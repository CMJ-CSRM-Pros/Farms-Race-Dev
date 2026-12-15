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
    });
    return elements.get(id);
  };
  const document = {querySelector: element, addEventListener() {}};
  const source = readFileSync(new URL('../web/app.js', import.meta.url), 'utf8');
  const context = {document, location: {hostname: 'localhost'}, window: {addEventListener() {}}, MutationObserver: class {observe() {}}, console};
  runInNewContext(source.replace(/\npoll\(\);\s*$/, ''), context);
  return {context, handlers, run: code => runInNewContext(code, context)};
}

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
