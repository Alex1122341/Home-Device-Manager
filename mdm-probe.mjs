import {randomUUID} from 'node:crypto';
import {pathToFileURL} from 'node:url';
const fields=['ModelName','ProductName','OSVersion','BuildVersion','DeviceCapacity','AvailableDeviceCapacity','BatteryLevel','IsSupervised'];
export function buildDeviceInformation(uuid=randomUUID()){
 if(!/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(uuid))throw Error('Invalid command UUID');
 return '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict><key>CommandUUID</key><string>'+uuid+'</string><key>Command</key><dict><key>RequestType</key><string>DeviceInformation</string><key>Queries</key><array>'+fields.map(x=>'<string>'+x+'</string>').join('')+'</array></dict></dict></plist>';
}
export async function enqueueReadOnlyProbe({apiKey,enrollmentId,baseUrl='http://127.0.0.1:9000',confirmed=false,request=fetch}={}){
 if(!confirmed||typeof apiKey!=='string'||!apiKey||typeof enrollmentId!=='string'||!/^[A-Za-z0-9_-]{8,128}$/.test(enrollmentId))throw Error('Owner confirmation and local MDM configuration required');
 const base=new URL(baseUrl);
 if(base.protocol!=='http:'||base.hostname!=='127.0.0.1'||base.username||base.password||base.pathname!=='/'||base.search||base.hash)throw Error('Only the loopback NanoMDM API is allowed');
 const commandUUID=randomUUID();
 const r=await request(new URL('/v1/enqueue/'+encodeURIComponent(enrollmentId),base),{method:'PUT',headers:{Authorization:'Basic '+Buffer.from('nanomdm:'+apiKey).toString('base64'),'Content-Type':'application/xml'},body:buildDeviceInformation(commandUUID),redirect:'error',signal:AbortSignal.timeout(10000)});
 if(!r.ok)throw Error('NanoMDM rejected the request');
 const payload=await r.json();const entry=payload?.status?.[enrollmentId];
 if(!entry||entry.error||entry.enqueue_error||entry.push_error||typeof entry.push_result!=='string'||!entry.push_result)throw Error('NanoMDM push acceptance not confirmed; check server locally before retrying');
 return {commandUUID,status:'NanoMDM reported push acceptance; device acknowledgement not verified'};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 try{const result=await enqueueReadOnlyProbe({apiKey:process.env.HDM_MDM_API_KEY,enrollmentId:process.env.HDM_ENROLLMENT_ID,baseUrl:process.env.HDM_MDM_BASE_URL||'http://127.0.0.1:9000',confirmed:process.argv.includes('--confirm-owner-device')});console.log(JSON.stringify(result));}
 catch{console.error('Read-only probe not confirmed. Check local configuration and NanoMDM server logs; do not assume delivery or retry blindly.');process.exitCode=1;}
}
