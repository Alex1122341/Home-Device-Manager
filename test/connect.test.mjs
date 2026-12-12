import test from 'node:test';
import assert from 'node:assert/strict';
import {connect} from '../onecontrol/simulator/connect.mjs';
const id = 'light-1';
const input = {id,confirmed:id,networkIdentity:id,pairingIdentity:id,code:'demo-only'};
test('SIM Connect confirms independent identities and grants read only', async t=>{
  const {trace,endpoint}=connect(input);
  t.diagnostic(trace.join(' -> '));
  assert.deepEqual(trace,['not-networked','confirmed','provisioned','network-verified','paired','authorized']);
  const get={version:1,commandId:'c1',deviceId:id,capability:'brightness',action:'get'};
  assert.equal((await endpoint.command('owner',get)).status,'verified');
  assert.equal((await endpoint.command('owner',{...get,action:'set',value:50})).status,'denied');
});
for(const [patch,status] of [[{confirmed:'other'},'wrong-target'],[{code:'secret'},'wrong-credentials'],
  [{networkIdentity:'other'},'wrong-network-identity'],[{pairingIdentity:'other'},'wrong-pairing-identity'],
  [{interrupt:'cancel'},'cancelled'],[{interrupt:'timeout'},'timeout'],[{id:'opaque-1'},'unsupported'],
  [{id:'not-a-fixture'},'unsupported']]) {
  test('SIM Connect failure '+status+' '+Object.keys(patch)[0],()=>{
    const r=connect({...input,...patch});
    assert.equal(r.status,status);
    assert.equal(r.paired,false);
    assert.equal(r.endpoint,undefined);
    if(r.trace.includes('provisioned')) assert.equal(r.online,false);
    assert(!JSON.stringify(r).includes('secret'));
  });
}
