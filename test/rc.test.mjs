import assert from 'node:assert/strict';
import test from 'node:test';
import {match} from '../onecontrol/drivers/phone.mjs';
import {propose} from '../onecontrol/drivers/adapt.mjs';
test('inventory fails closed and excludes untrusted fields',()=>{
  assert.equal(match({status:'not-paired'}).match,'unsupported');
  assert.equal(match({status:'paired'}).match,'candidate');
  const realShape=match({status:'paired',model:'iPhone1,1',osVersion:'1.0',serial:'private'});
  assert.equal(realShape.access,'read-only');
  assert(!JSON.stringify(realShape).includes('private'));
});
test('data adapter maps a dimmer alias and rejects ambiguous duplicates',()=>{
  const profile={version:1,category:'light',model:'Unknown-L42',fields:['dimmerPercent','switch']};
  assert.equal(propose(JSON.stringify(profile)).controls[0].capability,'brightness');
  profile.fields.push('levelPercent');
  assert.throws(()=>propose(JSON.stringify(profile)));
});
