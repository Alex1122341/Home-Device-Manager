import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {sanitizeDetails} from './paired-device.mjs';
const run=promisify(execFile);
const python=fileURLToPath(new URL('./data/usb-venv/Scripts/python.exe',import.meta.url));
const script=fileURLToPath(new URL('./scripts/read-wifi-iphone.py',import.meta.url));
export function sanitizeWifi(raw){
 if(raw?.status==='paired'&&raw.transport==='wifi')return {...sanitizeDetails(raw),transport:'wifi'};
 const allowed=new Set(['not-registered','wifi-owner-not-visible','not-paired','not-iphone','unavailable']);
 return {status:allowed.has(raw?.status)?raw.status:'unavailable'};
}
let pending;
export async function readWifiIPhone({platform=process.platform,execute=run}={}){
 if(platform!=='win32')return {status:'unavailable'};
 if(!pending)pending=(async()=>{try{const {stdout}=await execute(python,[script],{timeout:15000,maxBuffer:8192,windowsHide:true});return sanitizeWifi(JSON.parse(stdout.trim()));}catch{return {status:'unavailable'};}})().finally(()=>{pending=undefined;});
 return pending;
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 if(!process.argv.includes('--register-owner')){console.error('Explicit owner registration required.');process.exitCode=1;}
 else try{const {stdout}=await run(python,[script,'--register-owner'],{timeout:15000,maxBuffer:8192,windowsHide:true});const {status}=JSON.parse(stdout);const accepted=['registered','already-registered','single-usb-device-required','not-paired','not-iphone','unavailable'];console.log(JSON.stringify({status:accepted.includes(status)?status:'unavailable'}));if(!['registered','already-registered'].includes(status))process.exitCode=1;}catch{console.error('Owner registration unavailable.');process.exitCode=1;}
}
