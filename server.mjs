import http from 'node:http';
import {randomUUID} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {readUsbStatus} from './device-link.mjs';
import {readPairedIPhone} from './paired-device.mjs';
import {readWifiIPhone} from './wifi-device.mjs';
export const allowed = new Set(['DeviceInformation','AvailableOSUpdates','ScheduleOSUpdate','InstallApplication']);
export function createState(){return {devices:[{id:'demo-iphone',name:'Demo iPhone',model:'Synthetic iPhone',os:'Demo iOS',mode:'Simulation'}],commands:[]};}
export function enqueue(state,deviceId,type){
 if(!state.devices.some(d=>d.id===deviceId)||!allowed.has(type)) throw new Error('Invalid device or command');
 const command={id:randomUUID(),deviceId,type,status:'Simulated request — not sent',createdAt:new Date().toISOString()};
 state.commands.push(command); return command;
}
export function createServer(state=createState(),{scanUsb=readUsbStatus,scanPaired=readPairedIPhone,scanWifi=readWifiIPhone}={}){
 return http.createServer(async(req,res)=>{
 const json=(status,data)=>{res.writeHead(status,{'Content-Type':'application/json','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});res.end(JSON.stringify(data));};
 if(!['127.0.0.1','localhost'].some(h=>req.headers.host===h+':'+(req.socket.localPort)||req.headers.host===h))return json(403,{error:'Local host only'});
 try{
 if(req.method==='GET'&&req.url==='/'){res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});return res.end(await readFile(new URL('./index.html',import.meta.url)));}
 if(req.method==='GET'&&req.url==='/api/state')return json(200,state);
 if(req.method==='GET'&&req.url==='/api/usb-details')return json(200,await scanPaired());
 if(req.method==='GET'&&req.url==='/api/wifi-details')return json(200,await scanWifi());
 if(req.method==='GET'&&req.url==='/api/connection')return json(200,{usb:await scanUsb(),mdm:{status:'not-enrolled',commandsEnabled:false},remoteSupport:{method:'FaceTime',requiresOwnerApproval:true}});
 if(req.method==='POST'&&req.url==='/api/commands'){
 if(req.headers.origin!=='http://'+req.headers.host||req.headers['content-type']!=='application/json')return json(403,{error:'Same-origin JSON required'});
 let body='';for await(const chunk of req){body+=chunk;if(body.length>4096)return json(413,{error:'Request too large'});}
 const {deviceId,type}=JSON.parse(body);return json(201,enqueue(state,deviceId,type));
 }
 return json(404,{error:'Not found'});
 }catch{return json(400,{error:'Invalid request'});}
 });
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 createServer().listen(8080,'127.0.0.1',()=>console.log('HDM simulation: http://127.0.0.1:8080'));
}
