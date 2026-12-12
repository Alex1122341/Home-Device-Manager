import Ajv from 'ajv';
import schema from './v1/schema.json' with {type:'json'};

const ajv = new Ajv({strict:true});
ajv.addSchema(schema, 'contracts');
const checks = new Map(Object.keys(schema.definitions).map(name =>
  [name, ajv.getSchema('contracts#/definitions/' + name)]));

export function validate(name, value) {
  const check = checks.get(name);
  if (!check || !check(value)) throw new TypeError('Invalid ' + name + ': ' + ajv.errorsText(check?.errors));
  if (name === 'Device') {
    const names = value.capabilities.map(c => c.name);
    if (new Set(names).size !== names.length) throw new TypeError('Duplicate capability');
  }
  if (name === 'Authorization' && value.action === 'set' && value.capability === 'uptime')
    throw new TypeError('Read-only capability');
  return value;
}
