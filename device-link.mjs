import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
const run=promisify(execFile);
const script=String.raw`$ErrorActionPreference='Stop'; $phone=@(Get-PnpDevice -PresentOnly -Class WPD | Where-Object { $_.Status -eq 'OK' -and $_.FriendlyName -eq 'Apple iPhone' }); $app=@(Get-AppxPackage -Name 'AppleInc.AppleDevices' -ErrorAction SilentlyContinue); @{detected=($phone.Count -gt 0);appleDevices=($app.Count -gt 0)} | ConvertTo-Json -Compress`;
export async function readUsbStatus({platform=process.platform,execute=run}={}){
 if(platform!=='win32')return {status:'unavailable',appleDevices:'unknown',trust:'unknown'};
 try{
  const {stdout}=await execute('powershell.exe',['-NoProfile','-NonInteractive','-Command',script],{timeout:8000,maxBuffer:8192,windowsHide:true});
  const result=JSON.parse(stdout.trim());
  if(typeof result.detected!=='boolean'||typeof result.appleDevices!=='boolean')throw Error('Unexpected response');
  return {status:result.detected?'detected':'absent',appleDevices:result.appleDevices?'installed':'not-detected',trust:'unknown'};
 }catch{return {status:'unavailable',appleDevices:'unknown',trust:'unknown'};}
}
