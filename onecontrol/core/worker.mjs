// One trusted simulator request per process. No HTTP listener, tokens or DB access.
import {readFileSync} from 'node:fs';
import {household} from '../simulator/home.mjs';
import {checkResult} from '../drivers/sdk.mjs';
import {validate} from '../contracts/index.mjs';

const {id, state, command, fault, profile} = JSON.parse(readFileSync(0,'utf8'));
const endpoint = household().find(d => d.id === id);
if (!endpoint || endpoint.discover().status !== 'discovered' ||
    endpoint.identify(profile ?? undefined).status !== 'identified') {
  process.stdout.write(JSON.stringify({status:'unsupported'}));
} else {
  endpoint.join('demo-only');
  endpoint.pair('demo-only');
  if (state) endpoint.restoreValues(state);
  if (!command) {
    process.stdout.write(JSON.stringify(endpoint.state));
  } else {
    validate('Command', command);
    if (id !== command.deviceId) throw Error('Target mismatch');
    endpoint.authorize('core',command.capability,command.action);
    const reply = await endpoint.command('core',command,fault);
    if (reply.result) checkResult(command,reply.result);
    process.stdout.write(JSON.stringify(reply));
  }
}
