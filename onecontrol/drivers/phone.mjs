// Fixed, repository-owned adapter. Read only, no network fallback or pairing.
import {readPairedIPhone} from '../../paired-device.mjs';
export function match(record) {
  if (record.status !== 'paired') return {match:'unsupported',reason:record.status};
  if (!record.model || !record.osVersion) return {match:'candidate'};
  return {match:'exact',transport:'trusted-usb',driver:'apple.inventory.v1',
    model:record.model,system:record.osVersion,battery:record.battery,access:'read-only'};
}
if (process.argv.includes('--observe')) {
  const first=match(await readPairedIPhone());
  const second=match(await readPairedIPhone());
  console.log(JSON.stringify({first,second,consistent:first.match==='exact' &&
    first.model===second.model && first.system===second.system}));
}
