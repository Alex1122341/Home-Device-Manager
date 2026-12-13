import {setTimeout as wait} from 'node:timers/promises';

export function one(items, error) {
  if (items.length!==1) throw new Error(error);
  return items[0];
}
export function scale(n, divisor) {
  if (typeof n!=='number' && typeof n!=='bigint') return null;
  return Number.isSafeInteger(Number(n)) ? Number(n)/divisor : null;
}
export function oneNetwork(interfaces) {
  const names=Object.entries(interfaces).filter(([,ips])=>ips.some(i=>!i.internal));
  const [name,ips]=one(names,'network');
  if (!ips.some(i=>i.family==='IPv6') || !ips.some(i=>i.family==='IPv4' &&
    /^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(i.address))) throw new Error('network');
  return name;
}
export async function meter(endpoints,clusters) {
  const get=c=>endpoints.map(e=>e.getClusterClient(c)).filter(Boolean);
  const relay=one(get(clusters.OnOff),'relay');
  async function readPower(){
    const p=await relay.getOnOffAttribute(true);
    if(typeof p!=='boolean') throw new Error('unverified');
    return p;
  }
  async function optional(cluster,method){
    const clients=get(cluster);
    if(clients.length!==1)return null;
    try{return await clients[0][method](true)}catch{return null}
  }
  return {
    readPower,
    async sample(){
      const power=await readPower();
      const watts=scale(await optional(clusters.ElectricalPowerMeasurement,'getActivePowerAttribute'),1000);
      const imported=await optional(clusters.ElectricalEnergyMeasurement,'getCumulativeEnergyImportedAttribute');
      return {power,watts,kwh:scale(imported?.energy,1000000),at:new Date().toISOString()};
    },
    async set(value){
      if(typeof value!=='boolean')throw new Error('invalid');
      if(value)await relay.on();else await relay.off();
    }
  };
}

// Only the local operator can start this single cycle. Never repeat an uncertain write.
export async function cycle(device,delay=wait) {
  const before=await device.readPower();
  if(typeof before!=='boolean')throw new Error('unverified');
  let changed=null,restored=null;
  try{
    await device.set(!before);
    await delay(2000);
    changed=await device.readPower();
  }catch{
    // Read again before deciding whether a restore is necessary.
  }finally{
    try{
      const current=await device.readPower();
      if(current===!before){
        await device.set(before);
        await delay(1200);
      }
    }catch{}
    try{restored=await device.readPower()}catch{}
  }
  return {before,changed,restored,status:restored!==before?'check-lamp':changed===!before?'verified':'unconfirmed'};
}
