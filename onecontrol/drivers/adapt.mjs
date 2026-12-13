import {validate} from '../contracts/index.mjs';

// Synthetic profile vocabulary. No executable strings or arbitrary URLs.
const profiles = new Map([
  ['switch', ['power','toggle',['tv','light']]],
  ['levelPercent', ['brightness','slider',['light']]],
  ['dimmerPercent', ['brightness','slider',['light']]],
  ['volumePercent', ['volume','slider',['tv']]],
  ['uptimeSeconds', ['uptime','display',['computer']]]
]);

export function propose(json) {
  const data = JSON.parse(json);
  if (!data || Object.keys(data).sort().join() !== 'category,fields,model,version' ||
      data.version !== 1 || !Array.isArray(data.fields) || !data.fields.length ||
      data.fields.length > profiles.size) throw new TypeError('Invalid candidate');
  const controls = data.fields.map(field => {
    const profile = profiles.get(field);
    if (!profile || !profile[2].includes(data.category)) throw new TypeError('Unsupported field');
    const [capability,widget] = profile;
    return {field,capability,widget};
  });
  const manifest = validate('DriverManifest',{version:1,driverId:'offline.'+data.category,
    revision:'1.0.0',category:data.category,models:[data.model],supports:controls.map(c=>c.capability)});
  return {status:'candidate',manifest,controls};
}
