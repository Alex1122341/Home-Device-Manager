import {config} from '@matter/nodejs/config';
import {networkInterfaces} from 'node:os';
import {join} from 'node:path';
import {createInterface} from 'node:readline';
import {setTimeout as wait} from 'node:timers/promises';
import {one,oneNetwork,meter,cycle} from './lamp.mjs';
config.loadProcessArgv=false;
config.loadProcessEnv=false;
config.loadConfigFile=false;
config.defaultStoragePath=join(process.env.LOCALAPPDATA,'HDM-Lab','matter-lamp-v1');
const {Environment,Logger,LogLevel,Seconds}=await import('@matter/main');
Logger.defaultLogLevel=LogLevel.FATAL;
Logger.log=()=>{};
const {ManualPairingCodeCodec}=await import('@matter/types');
const {CommissioningController}=await import('@project-chip/matter.js');
const {DclCertificateService}=await import('@matter/protocol');
const clusters=await import('@matter/main/clusters');
const send=(status,info={})=>console.log(JSON.stringify({status,...info}));
let controller,stage='network',used=false;
let input;
try{
  const net=oneNetwork(networkInterfaces());
  const guard=()=>{if(oneNetwork(networkInterfaces())!==net)throw new Error('network')};
  stage='controller';
  const env=Environment.default;
  controller=new CommissioningController({environment:{id:'lamp',environment:env},adminFabricLabel:'OneControl Lamp',
    autoConnect:false,enableOtaProvider:false});
  await controller.start();
  const ids=controller.getCommissionedNodes();
  let id=ids.length?one(ids,'ambiguous'):undefined;
  input=createInterface({input:process.stdin,terminal:false});
  send(id===undefined?'needs-code':'saved');
  let device;
  for await(const line of input){
    guard();
    if(line==='exit')break;
    if(line==='check'){
      stage='discovery';
      const list=await controller.discoverCommissionableDevices({}, {onIpNetwork:true,ble:false},undefined,Seconds(6));
      send('windows',{count:list.length});
      continue;
    }
    if(id===undefined){
      stage='code';
      if(!/^\d{11}(\d{10})?$/.test(line))throw new Error('invalid');
      const {shortDiscriminator,passcode}=ManualPairingCodeCodec.decode(line);
      stage='discovery';
      const candidates=await controller.discoverCommissionableDevices({shortDiscriminator},{onIpNetwork:true,ble:false},undefined,Seconds(8));
      const descriptor=one(candidates,'ambiguous');
      if((descriptor.D>>8)!==shortDiscriminator || !descriptor.CM)throw new Error('closed');
      stage='trust';
      const trust=new DclCertificateService(env,{acceptTestCertificates:false,fetchTestCertificates:false,fetchGithubCertificates:false,updateInterval:null});
      await trust.construction;
      guard();
      stage='pairing';
      const peer=await controller.node.peers.forDescriptor(descriptor);
      await peer.commission({fabric:controller.fabric,passcode,onAttestationFailure:false,autoSubscribe:false});
      id=peer.peerAddress.nodeId;
      send('paired');
    }
    if(!device){
      stage='connect';
      const node=await controller.connectNode(id,{autoSubscribe:false,autoConnect:true});
      for(let i=0;i<150&&!node.remoteInitializationDone;i++)await wait(200);
      if(!node.remoteInitializationDone)throw new Error('not connected');
      stage='model';
      const basic=node.getRootClusterClient(clusters.BasicInformation);
      const product=await basic.getProductNameAttribute(true);
      if(!/\bKP125M\b/i.test(product))throw new Error('unexpected model');
      device=await meter(node.getDevices(),clusters);
    }
    if(line==='revoke'){
      stage='revoke';
      await controller.node.peers.get(controller.fabric.addressOf(id)).decommission();
      send('revoked');break;
    }
    if(line==='cycle'&&!used){
      used=true;
      stage='cycle';
      send('result', {result:await cycle(device)});
    }
    stage='read';
    send('sample',await device.sample());
  }
}catch{send('failed',{stage})}
finally{input?.close();await controller?.close().catch(()=>{});process.stdin.pause();process.exitCode=0}
