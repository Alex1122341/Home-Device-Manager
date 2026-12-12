import examples from '../fixtures/devices.json' with {type:'json'};
import unknown from '../fixtures/unknown.json' with {type:'json'};
import onboarding from '../fixtures/onboarding.json' with {type:'json'};
import {validate} from '../contracts/index.mjs';
import {propose} from '../drivers/adapt.mjs';
import {run, checkReply} from '../drivers/sdk.mjs';

const bridge = validate('HardwareNode', onboarding.HardwareNode);
const report = (status, details = {}) => structuredClone({simulation:true, status, ...details});
const pin = 'demo-only';

function inventory() {
  const records = structuredClone(examples);
  const buds = structuredClone(records[0]);
  Object.assign(buds.Device, {deviceId:'buds-1', category:'earbuds', driverId:'demo-buds'});
  buds.Device.capabilities = buds.Device.capabilities.slice(0,1);
  Object.assign(buds.DriverManifest, {category:'earbuds', driverId:'demo-buds', supports:['volume']});
  records.push(buds);
  return records.map(({Device,DriverManifest}) => ({
    id:Device.deviceId, device:Device, manifest:DriverManifest,
    model:Device.category === 'light' ? unknown.model : 'demo',
    transport:Device.category === 'earbuds' ? 'ble' : 'mdns'
  })).concat({id:'opaque-1',model:'Opaque',transport:'manual'});
}

// One synthetic endpoint per instance. No platform, network or wall-clock access.
export function household() {
  return inventory().map(record => new Endpoint(record));
}

class Endpoint {
  #record;
  #identity;
  #phase = 'unseen';
  #online = false;
  #grant;
  #mapping;

  constructor(record) { this.#record = record; }
  get id() { return this.#record.id; }
  get state() {
    return report(this.#phase, {id:this.id, online:this.#online,
      grant:this.#grant, capabilities:this.#record.device?.capabilities ?? []});
  }

  discover(identity = this.id) {
    const {model,transport} = this.#record;
    const candidate = validate('DiscoveryCandidate', {version:1,candidateId:identity,model,transport});
    if (identity !== this.id) return report('identity-change');
    if (this.#identity) return report('duplicate');
    this.#identity = identity;
    this.#phase = 'discovered';
    return report(this.#phase,{candidate});
  }

  identify(mapping = unknown) {
    if (this.#phase !== 'discovered') return report('wrong-stage');
    const {device,model} = this.#record;
    if (!device) return report('unsupported');
    if (model === unknown.model) {
      const saved = JSON.stringify(mapping);
      const {manifest} = propose(saved);
      if (manifest.models[0] !== model || manifest.category !== device.category ||
          manifest.supports.length !== device.capabilities.length ||
          !device.capabilities.every(c => manifest.supports.includes(c.name)))
        return report('incompatible');
      this.#mapping = saved;
      this.#record.manifest = manifest;
      device.driverId = manifest.driverId;
    }
    this.#phase = 'identified';
    return report(this.#phase,{manifest:this.#record.manifest});
  }

  #session(state) {
    return validate('ConnectSession',{version:1, sessionId:'session-'+this.id,candidateId:this.id,state});
  }

  join(code) {
    if (this.#phase !== 'identified') return report('wrong-stage');
    if (code !== pin) return report('wrong-credentials',{session:this.#session('failed')});
    this.#online = true;
    this.#phase = 'joined';
    return report(this.#phase,{session:this.#session('joined')});
  }

  cancel() {
    if (!['identified','joined'].includes(this.#phase)) return report('wrong-stage');
    this.#online = false;
    this.#phase = 'discovered';
    return report('cancelled');
  }

  pair(code) {
    if (this.#phase !== 'joined') return report('wrong-stage');
    if (code !== pin) return report('wrong-credentials');
    this.#phase = 'paired';
    return report(this.#phase,{session:this.#session('paired')});
  }

  authorize(principal, capability, action) {
    if (this.#phase !== 'paired') return report('wrong-stage');
    const field = this.#record.device.capabilities.find(c => c.name === capability);
    if (!field || (action === 'set' && field.access === 'read')) return report('unsupported');
    this.#grant = validate('Authorization',{version:1,grantId:'grant-'+this.id,
      principal,capability,action,deviceId:this.id,state:'active'});
    return report('authorized');
  }

  revoke() {
    if (this.#grant) this.#grant.state = 'revoked';
  }

  connect(online) {
    if (this.#phase !== 'paired' || typeof online !== 'boolean') return report('wrong-stage');
    this.#online = online;
    return report(online ? 'connected' : 'offline');
  }

  // Restore only values for this exact fixture. Never import permissions or drivers.
  restoreValues(values) {
    if (this.#phase !== 'paired' || this.#grant) throw new Error('Restore before authorization');
    const device = structuredClone(this.#record.device);
    if (values.length !== device.capabilities.length) throw new Error('Profile changed');
    for (const [i, field] of device.capabilities.entries()) {
      const saved = validate('Capability', values[i]);
      if (saved.name !== field.name) throw new Error('Profile changed');
      field.value = saved.value;
    }
    this.#record.device = validate('Device', device);
  }

  // Recreate the host from serialized pairing and profile data. Grants are volatile.
  restart() {
    if (this.#phase !== 'paired') throw new Error('Pair first');
    const saved = JSON.parse(JSON.stringify({mapping:this.#mapping, device:this.#record.device, online:this.#online}));
    const restored = household().find(x => x.id === this.id);
    restored.discover();
    if (restored.identify(saved.mapping && JSON.parse(saved.mapping)).status !== 'identified')
      throw new Error('Profile mismatch');
    restored.#record.device = validate('Device',saved.device);
    restored.#phase = 'paired';
    restored.#online = saved.online;
    return restored;
  }

  async command(principal, input, fault = 'none') {
    let cmd;
    try { cmd = validate('Command',structuredClone(input)); }
    catch { return report('invalid'); }
    const {manifest,device,transport} = this.#record;
    if (!device || cmd.deviceId !== this.id || !manifest.supports.includes(cmd.capability))
      return report('unsupported');
    const grant = this.#grant;
    if (this.#phase !== 'paired' || grant?.state !== 'active' || grant.principal !== principal ||
        grant.capability !== cmd.capability || grant.action !== cmd.action) return report('denied');
    if (!this.#online) return report('offline');
    if (!['none','timeout','lost-write','lost-reply','mismatch'].includes(fault)) return report('invalid');

    const before = structuredClone(device);
    const staged = structuredClone(device);
    const field = staged.capabilities.find(c => c.name === cmd.capability);
    const driver = {
      manifest,
      execute: async request => {
        if (fault !== 'lost-write') field.value = request.value;
      },
      read: async () => {
        if (fault === 'timeout') throw Object.assign(new Error(),{code:'timeout'});
        if (fault === 'mismatch') return before.capabilities.find(c => c.name === field.name);
        return field;
      }
    };
    let result, frames;
    if (transport === 'ble') {
      const header = {version:1,nodeId:bridge.nodeId,messageId:'msg-'+cmd.commandId};
      const request = validate('Envelope',{...header,direction:'host-to-mcu',payload:cmd});
      const reply = {...header,direction:'mcu-to-host',payload:await run(driver,device,request.payload)};
      result = checkReply(request,reply);
      frames = {request,reply};
    } else result = await run(driver,device,cmd);

    if (fault === 'lost-reply') return report('timeout');
    if (this.#grant !== grant || grant.state !== 'active') return report('denied');
    if (!this.#online) return report('offline');
    if (device !== this.#record.device) return report('conflict');
    if (result.status === 'verified') this.#record.device = staged;
    return report(result.error ?? result.status,{result,frames,before:before.capabilities,after:this.state.capabilities});
  }
}
