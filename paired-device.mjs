import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {fileURLToPath} from 'node:url';
const run=promisify(execFile);
const python=fileURLToPath(new URL('./data/usb-venv/Scripts/python.exe',import.meta.url));
const script=fileURLToPath(new URL('./scripts/read-paired-iphone.py',import.meta.url));
export function sanitizeDetails(raw){
 const allowed=new Set(['single-usb-device-required','not-paired','not-iphone','unavailable']);
 if(raw?.status!=='paired')return {status:allowed.has(raw?.status)?raw.status:'unavailable'};
 const safe=(v,pattern)=>typeof v==='string'&&pattern.test(v)?v:null;
 return {status:'paired',model:safe(raw.model,/^iPhone[0-9]{1,3},[0-9]{1,3}$/),osVersion:safe(raw.osVersion,/^\d{1,3}(\.\d{1,3}){0,3}$/),build:safe(raw.build,/^[A-Za-z0-9]{1,24}$/),battery:Number.isInteger(raw.battery)&&raw.battery>=0&&raw.battery<=100?raw.battery:null};
}
let pending;
export async function readPairedIPhone({platform=process.platform,execute=run}={}){
 if(platform!=='win32')return {status:'unavailable'};
 if(!pending)pending=(async()=>{try{const {stdout}=await execute(python,[script],{timeout:15000,maxBuffer:8192,windowsHide:true});return sanitizeDetails(JSON.parse(stdout.trim()));}catch{return {status:'unavailable'};}})().finally(()=>{pending=undefined;});
 return pending;
}
