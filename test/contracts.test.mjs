import test from 'node:test';
import assert from 'node:assert/strict';
import samples from '../onecontrol/fixtures/devices.json' with {type:'json'};
import onboarding from '../onecontrol/fixtures/onboarding.json' with {type:'json'};
import unknown from '../onecontrol/fixtures/unknown.json' with {type:'json'};
import {validate} from '../onecontrol/contracts/index.mjs';
import {checkReply,run} from '../onecontrol/drivers/sdk.mjs';
import {propose} from '../onecontrol/drivers/adapt.mjs';

const tv = samples[0];
for (const records of [...samples,onboarding]) {
  for (const [name,value] of Object.entries(records)) {
    test((records.Device?.category ?? 'setup')+' '+name,()=>{
      assert.equal(validate(name,value),value);
      assert.throws(()=>validate(name,{...value,version:2}));
      const copy = {...value};
      delete copy[Object.keys(copy)[1]];
      assert.throws(()=>validate(name,copy));
    });
  }
}
for (const {Device,Command,Result,DriverManifest} of samples) {
  test('round trip '+Device.category,async()=>{
    const state = structuredClone(Device.capabilities[0]);
    const driver = {manifest:DriverManifest,execute:async cmd=>{state.value=cmd.value;},read:async()=>state};
    assert.deepEqual(await run(driver,Device,Command),Result);
  });
}
for (const patch of [{value:-1},{value:101},{value:1.5},{value:'25'},{action:'delete'},
  {capability:'unknown'},{capability:'uptime'},{capability:'power'},{extra:true}]) {
  test('reject '+JSON.stringify(patch),()=>assert.throws(()=>validate('Command',{...tv.Command,...patch})));
}
test('malformed and duplicate',()=>{
  assert.throws(()=>validate('Command',null));
  assert.throws(()=>validate('Device',{...tv.Device,capabilities:[...tv.Device.capabilities,tv.Result.observed]}));
});
test('unsupported requests never dispatch',async()=>{
  let calls=0;
  const driver={manifest:tv.DriverManifest,execute:()=>calls++};
  for(const patch of [{capability:'brightness'},{deviceId:'other'}])
    assert.equal((await run(driver,tv.Device,{...tv.Command,...patch})).error,'unsupported');
  assert.equal(calls,0);
});
test('dispatch alone does not establish success',async()=>{
  const driver={manifest:tv.DriverManifest,execute:async()=>true,read:async()=>tv.Device.capabilities[0]};
  assert.equal((await run(driver,tv.Device,tv.Command)).error,'mismatch');
  for(const code of ['timeout','denied','unavailable']) {
    driver.read=async()=>{throw Object.assign(new Error(),{code});};
    assert.equal((await run(driver,tv.Device,tv.Command)).error,code);
  }
});
test('MCU correlation and typed payload',()=>{
  const common={version:1,nodeId:'bridge',messageId:'m1'};
  const req={...common,direction:'host-to-mcu',payload:tv.Command};
  const res={...common,direction:'mcu-to-host',payload:tv.Result};
  assert.deepEqual(checkReply(req,res),tv.Result);
  for(const patch of [{version:2},{nodeId:'other'},{messageId:'m2'},{payload:tv.Command},
      {payload:{...tv.Result,commandId:'wrong'}},{payload:{...tv.Result,observed:tv.Device.capabilities[0]}}])
    assert.throws(()=>checkReply(req,{...res,...patch}));
});
test('unknown model produces reproducible controls from data only',()=>{
  const saved=JSON.stringify(unknown);
  const plan=propose(saved);
  assert.equal(plan.status,'candidate');
  assert.deepEqual(plan.controls.map(c=>c.widget),['toggle','slider']);
  assert.deepEqual(plan.manifest.supports,['power','brightness']);
  assert.deepEqual(propose(JSON.stringify(JSON.parse(saved))),plan);
});
test('reject unsafe or unsupported proposals',()=>{
  assert.throws(()=>propose('{'));
  for(const patch of [{fields:['switch','switch']},{fields:['volumePercent']},{fields:['constructor']},
    {fields:['unknown']},{script:'execute()'},{model:'../fake'},{version:2}])
    assert.throws(()=>propose(JSON.stringify({...unknown,...patch})));
});
