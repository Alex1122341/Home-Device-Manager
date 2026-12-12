import {validate} from '../contracts/index.mjs';

export function checkResult(command, result) {
  validate('Command', command);
  validate('Result', result);
  if (result.commandId !== command.commandId || result.deviceId !== command.deviceId)
    throw new TypeError('Unrelated result');
  if (result.status === 'verified' && (result.observed.name !== command.capability ||
      (command.action === 'set' && command.value !== result.observed.value)))
    throw new TypeError('Mismatched observation');
  return result;
}

export function checkReply(request, reply) {
  validate('Envelope',request);
  validate('Envelope',reply);
  if (request.direction !== 'host-to-mcu' || reply.direction !== 'mcu-to-host' ||
      request.nodeId !== reply.nodeId || request.messageId !== reply.messageId)
    throw new TypeError('Unrelated envelope');
  return checkResult(request.payload, reply.payload);
}

// Contract harness only. No dynamic imports, authorization or real transport.
export async function run(driver, device, input) {
  validate('Device',device);
  const manifest = validate('DriverManifest',driver.manifest);
  const cmd = Object.freeze({...validate('Command',input)});
  const {commandId, deviceId, capability} = cmd;
  const base = {version:1, commandId, deviceId};
  const fail = error => validate('Result',{...base,status:'failed',error});
  if (deviceId !== device.deviceId || manifest.driverId !== device.driverId ||
      manifest.category !== device.category || !manifest.supports.includes(capability) ||
      !device.capabilities.some(c => c.name === capability)) return fail('unsupported');
  let observed;
  try {
    if (cmd.action === 'set') await driver.execute(cmd);
    observed = await driver.read(capability);
  } catch (e) {
    return fail(['timeout','denied','unsupported'].includes(e?.code) ? e.code : 'unavailable');
  }
  validate('Capability',observed);
  if (observed.name !== capability || (cmd.action === 'set' && observed.value !== cmd.value))
    return fail('mismatch');
  return checkResult(cmd,{...base,status:'verified',observed});
}
