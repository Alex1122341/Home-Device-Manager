import test from 'node:test';
import assert from 'node:assert/strict';
import {household} from '../onecontrol/simulator/home.mjs';
import {checkReply} from '../onecontrol/drivers/sdk.mjs';
import samples from '../onecontrol/fixtures/devices.json' with {type:'json'};
import unknown from '../onecontrol/fixtures/unknown.json' with {type:'json'};

const find = id => household().find(d => d.id === id);
const tv = samples[0].Command;
const pin = 'demo-only';
function expect(reply, status) {
  assert.equal(reply.simulation,true);
  assert.equal(reply.status,status);
}
function onboard(d) {
  assert.equal(d.state.online,false);
  expect(d.discover(),'discovered');
  expect(d.identify(),'identified');
  assert.equal(d.join(pin).session.state,'joined');
  assert.equal(d.pair(pin).session.state,'paired');
}
function ready(cmd = tv) {
  const d = find(cmd.deviceId);
  onboard(d);
  expect(d.authorize('owner',cmd.capability,cmd.action),'authorized');
  return d;
}

test('SIM inventory distinguishes all five profiles',()=>{
  assert.deepEqual(household().map(d=>[d.id,...d.state.capabilities.map(c=>c.name)]),[
    ['tv-1','volume','power'],['light-1','brightness','power'],['computer-1','uptime'],
    ['buds-1','volume'],['opaque-1']
  ]);
});
for (const {Command,Result} of samples) {
  test('SIM full lifecycle '+Command.deviceId,async t=>{
    const d = ready(Command);
    const reply = await d.command('owner',Command);
    expect(reply,'verified');
    assert.deepEqual(reply.result,Result);
    assert.deepEqual(d.state.capabilities,reply.after);
    t.diagnostic('SIM '+Command.capability+' '+reply.before[0].value+' -> '+reply.after[0].value);
  });
}
test('SIM virtual BLE bridge reads volume through correlated envelopes',async()=>{
  const cmd = {...tv,deviceId:'buds-1'};
  const d = ready(cmd);
  const {frames,result} = await d.command('owner',cmd);
  assert.equal(frames.request.nodeId,'bridge');
  assert.equal(checkReply(frames.request,frames.reply).observed.value,40);
  assert.deepEqual(result,frames.reply.payload);
  assert.equal(d.state.capabilities[0].value,40);
});
test('SIM unknown profile stays visible without control',async()=>{
  const d = find('opaque-1');
  expect(d.discover(),'discovered');
  expect(d.identify(),'unsupported');
  expect(d.join(pin),'wrong-stage');
  expect(await d.command('owner',{...tv,deviceId:d.id}),'unsupported');
});
test('SIM identity conflict and duplicate never replace paired device',()=>{
  const d = ready();
  const before = d.state;
  expect(d.discover(),'duplicate');
  expect(d.discover('replacement'),'identity-change');
  assert.deepEqual(d.state,before);
});
test('SIM wrong credentials and cancel roll back onboarding',()=>{
  const d = find(tv.deviceId);
  d.discover();
  const before = d.state;
  d.identify();
  expect(d.pair(pin),'wrong-stage');
  expect(d.join('bad'),'wrong-credentials');
  assert.equal(d.state.online,false);
  d.join(pin);
  expect(d.pair('bad'),'wrong-credentials');
  expect(d.authorize('owner','volume','set'),'wrong-stage');
  expect(d.cancel(),'cancelled');
  assert.deepEqual(d.state,before);
  d.identify();
  d.join(pin);
  expect(d.pair(pin),'paired');
});
test('SIM pairing grants no authority and grants are scoped',async()=>{
  const d = find(tv.deviceId);
  onboard(d);
  expect(await d.command('owner',tv),'denied');
  d.authorize('owner','volume','set');
  const before = d.state;
  expect(await d.command('guest',tv),'denied');
  expect(await d.command('owner',{...tv,capability:'power',value:false}),'denied');
  const {value,...get} = tv;
  expect(await d.command('owner',{...get,action:'get'}),'denied');
  assert.deepEqual(d.state,before);
  d.revoke();
  expect(await d.command('owner',tv),'denied');
});
test('SIM reject malformed, unsupported and wrong-target commands',async()=>{
  const d = ready();
  const before = d.state;
  for(const patch of [{value:101},{action:'install'},{version:0}])
    expect(await d.command('owner',{...tv,...patch}),'invalid');
  for(const patch of [{deviceId:'buds-1'},{capability:'brightness'}])
    expect(await d.command('owner',{...tv,...patch}),'unsupported');
  assert.deepEqual(d.state,before);
});
for(const [fault,status] of [['timeout','timeout'],['lost-write','mismatch'],
    ['lost-reply','timeout'],['mismatch','mismatch']]) {
  test('SIM rollback on '+fault,async()=>{
    const d = ready();
    const before = d.state;
    expect(await d.command('owner',tv,fault),status);
    assert.deepEqual(d.state,before);
    expect(await d.command('owner',tv),'verified');
  });
}
test('SIM offline and reconnect',async()=>{
  const d = ready();
  d.connect(false);
  expect(await d.command('owner',tv),'offline');
  assert.equal(d.state.capabilities[0].value,20);
  d.connect(true);
  expect(await d.command('owner',tv),'verified');
});
test('SIM revocation during dispatch cancels staged write',async()=>{
  const d = ready();
  const pending = d.command('owner',tv);
  d.revoke();
  expect(await pending,'denied');
  assert.equal(d.state.capabilities[0].value,20);
});
test('SIM stale concurrent write cannot overwrite first commit',async()=>{
  const d = ready();
  const [first,second] = await Promise.all([d.command('owner',tv),
    d.command('owner',{...tv,commandId:'second',value:90})]);
  expect(first,'verified');
  expect(second,'conflict');
  assert.equal(d.state.capabilities[0].value,40);
});
test('SIM reject wrong model and incomplete adapter without advancing',()=>{
  const d = find('light-1');
  d.discover();
  expect(d.identify({...unknown,model:'other'}),'incompatible');
  expect(d.identify({...unknown,fields:['switch']}),'incompatible');
  assert.equal(d.state.status,'discovered');
  assert.equal(d.identify().manifest.driverId,'offline.light');
});
test('SIM replay serialized mapping after restart with fresh authorization',async()=>{
  const cmd = samples[1].Command;
  const d = ready(cmd);
  await d.command('owner',cmd);
  const restored = d.restart();
  assert.equal(restored.state.capabilities[0].value,80);
  expect(await restored.command('owner',cmd),'denied');
  restored.authorize('owner','brightness','set');
  expect(await restored.command('owner',{...cmd,value:0}),'verified');
  assert.equal(restored.state.capabilities[0].value,0);
  assert.equal(d.state.capabilities[0].value,80);
});
