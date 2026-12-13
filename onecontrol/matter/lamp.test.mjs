import {test} from 'node:test';
import assert from 'node:assert/strict';
import {cycle,meter,oneNetwork,scale} from './lamp.mjs';
const delay=async()=>{};
for(const initial of [true,false])test('restore from '+initial,async()=>{
  const writes=[];let state=initial;
  const result=await cycle({readPower:async()=>state,set:async v=>{state=v;writes.push(v)}},delay);
  assert.equal(result.status,'verified');assert.deepEqual(writes,[!initial,initial]);
});
test('lost reply after change restores without repeating',async()=>{
  const writes=[]; let power=false;
  const result=await cycle({readPower:async()=>power,set:async v=>{power=v;writes.push(v);if(v)throw Error()}},delay);
  assert.equal(result.status,'unconfirmed');assert.equal(result.restored,false);assert.deepEqual(writes,[true,false]);
});
test('lost restoration is explicit',async()=>{
  let power=true;
  assert.equal((await cycle({readPower:async()=>power,set:async v=>{if(v)throw Error();power=v}},delay)).status,'check-lamp');
});
test('remote only; missing total and measured zero are distinct',async()=>{
  const relay={getOnOffAttribute:async remote=>{assert.equal(remote,true);return false}};
  const m=await meter([{getClusterClient:id=>[relay,{getActivePowerAttribute:async()=>0n}][id]}],{OnOff:0,ElectricalPowerMeasurement:1,ElectricalEnergyMeasurement:2});
  const r=await m.sample();assert.equal(r.watts,0);assert.equal(r.kwh,null);assert.equal(scale(1250000n,1e6),1.25);
});
test('reject multiple interfaces and ambiguous relay',async()=>{
  assert.throws(()=>oneNetwork({a:[{}],b:[{}]}));await assert.rejects(meter([],{}));
});
