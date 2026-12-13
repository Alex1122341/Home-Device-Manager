'use strict';
const $=s=>document.querySelector(s), panel=$('#panel'), nav=$('nav');
let key='', devices=[], page='设备', busy=false;
const names={'tv-1':'客厅电视','light-1':'智能灯','computer-1':'电脑','buds-1':'蓝牙耳机'};
function el(parent,tag,text=''){
  const item=document.createElement(tag);item.textContent=text;parent.append(item);return item;
}
function field(parent,name,value='',options){
  const label=el(parent,'label',name+' ');
  const input=el(label,options?'select':'input');
  if(options) for(const o of options)el(input,'option',o);
  input.value=value;return input;
}
function say(text,failed=false){
  $('#msg').textContent=text;$('#msg').className=failed?'error':'';
}
async function task(fn){
  if(busy)return;
  busy=true;document.querySelector('main').inert=true;say('正在核对…');
  try{await fn();if($('#msg').textContent==='正在核对…')say('');}
  catch(e){say(e.message,true)}
  finally{busy=false;document.querySelector('main').inert=false}
}
function button(p,text,fn){
  const b=el(p,'button',text);b.onclick=()=>task(fn);return b;
}
async function api(path,data){
  const r=await fetch('/'+path,{method:data?'POST':'GET',headers:{Authorization:'Bearer '+key,
    'Content-Type':'application/json'},body:data?JSON.stringify(data):undefined});
  const result=await r.json();
  if(!r.ok)throw Error(r.status+' · '+result.status);
  return result;
}
async function show(which){
  const ids=(await api('devices')).devices;
  devices=await Promise.all(ids.map(id=>api('devices/'+id+'/status')));
  page=which;panel.replaceChildren();nav.replaceChildren();
  $('#login').hidden=true;nav.hidden=false;
  for(const title of ['设备','接入','驱动','授权','记录','设置']){
    button(nav,title,()=>show(title)).setAttribute('aria-current',String(title===which));
  }
  el(panel,'h1',which==='设备'?'我的家 · '+ids.length+' 台模拟设备':which);
  if(which==='设备'){
    if(!ids.length)button(panel,'添加首台设备',()=>show('接入'));
    const grid=el(panel,'div');grid.className='grid';
    devices.forEach(d=>card(grid,d));
    button(panel,'刷新',()=>show(page));
  }
  if(which==='接入')await connect();
  if(which==='授权')await grants();
  if(which==='驱动')for(const d of devices)driver(d);
  if(which==='记录')for(const e of (await api('events')).events){
    el(panel,'article',[e.created+' UTC',e.actor||'—',e.operation,e.device,e.outcome].filter(Boolean).join(' · '));
  }
  if(which==='设置'){
    el(panel,'p','本机 SQLite · 令牌仅保存在当前页面内存中。真实 iPhone 只读检查需已信任 USB 连接。');
    button(panel,'退出',()=>location.reload());
  }
}
function card(grid,d){
  const box=el(grid,'article'),deviceId=d.deviceId;
  el(box,'div',d.room+' / '+(d.online?'模拟在线':'离线 · 上次读数')).className='tag';
  el(box,'h2',names[deviceId]+' · '+deviceId);
  el(box,'p','最近回读 '+(d.lastSeen?d.lastSeen+' UTC':'暂无'));
  for(const c of d.capabilities){
    el(box,'strong',c.name+' · '+c.value);
    let input;
    if(c.access==='read-write'&&c.name!=='power'){
      input=field(box,'目标 '+c.name,c.value);input.type='number';input.min=0;input.max=100;
    }
    const action=c.access==='read'?'get':'set';
    button(box,action==='get'?'读取':input?'应用':c.value?'关闭':'打开',async()=>{
      const cmd={version:1,commandId:crypto.randomUUID(),deviceId,capability:c.name,action};
      if(action==='set')cmd.value=input?input.valueAsNumber:!c.value;
      const r=await api('commands',cmd);
      if(r.result.status!=='verified')throw Error('尚未确认');
      await show('设备');say('模拟回读已确认 · '+c.name+' '+r.result.observed.value);
    }).disabled=!d.online;
    el(box,'hr');
  }
  const detail=el(box,'details');el(detail,'summary','档案与维护');
  const room=field(detail,'房间',d.room),note=field(detail,'维护备注',d.maintenance);
  button(detail,'保存',async()=>{await api('passport',{deviceId,room:room.value,maintenance:note.value});await show(page)});
  button(detail,d.online?'模拟断线':'恢复连接',async()=>{await api('connectivity',{deviceId,online:!d.online});await show(page)});
}
async function connect(){
  el(panel,'p','仅注册模拟设备。真实网络候选需在本机单独验证。');
  const box=el(panel,'article');
  const available=Object.keys(names).filter(id=>!devices.some(d=>d.deviceId===id));
  for(const id of available)button(box,names[id],async()=>{
    box.replaceChildren();el(box,'h2','确认模拟目标 · '+id);
    el(box,'p','确认后将模拟配网、配对并读取状态。');
    button(box,'确认接入',async()=>{await api('register',{deviceId:id});await show('设备');say(id+' · 模拟配对完成')});
    button(box,'取消',()=>show('接入'));
  });
  if(!available.length)el(box,'p','全部模拟设备已添加');
  button(panel,'检查已信任的 USB iPhone',async()=>{
    const r=(await api('phone',{})).observation;
    say(r.consistent?'USB 只读 · '+r.second.model+' / iOS '+r.second.system:'未确认连接，请检查 USB 与手机信任状态',!r.consistent);
  });
  for(const c of (await api('candidates')).candidates)
    el(panel,'article',c.service+' · '+c.model+' · 未授权 / 仅发现 · '+c.lastSeen);
}
function driver(d){
  const box=el(panel,'article'),deviceId=d.deviceId;
  el(box,'h2',deviceId+' / 本地模拟');
  if(!d.profile){el(box,'p','内置驱动');return}
  el(box,'p',d.profile.model+' · '+d.profile.fields.join(' / '));
  button(box,d.profile.fields.includes('dimmerPercent')?'恢复默认映射':'试装调光映射',async()=>{
    await api('install',{deviceId,mapping:{...d.profile,fields:d.profile.fields.includes('dimmerPercent')?['switch','levelPercent']:['dimmerPercent','switch']}});
    await show(page);
  });
  button(box,'回滚',async()=>{await api('rollback',{deviceId});await show(page)}).disabled=!d.rollback;
}
async function grants(){
  const box=el(panel,'article'),agent=field(box,'Agent 名称','helper');
  button(box,'创建身份',async()=>{
    const r=await api('agents',{agent:agent.value});
    const token=field(box,'一次性显示的令牌',r.token);token.readOnly=true; token.select();
  });
  el(box,'p','每项授权有效期 24 小时。电源写入另需单次批准。');
  const choices=devices.flatMap(d=>d.capabilities.flatMap(c=>(c.access==='read'?['get']:['get','set']).map(a=>[d.deviceId,c.name,a].join(' / '))));
  if(choices.length){
    const scope=field(box,'权限',choices[0],choices);
    button(box,'授予权限',async()=>{
      const [deviceId,capability,action]=scope.value.split(' / ');
      await api('grant',{agent:agent.value,deviceId,capability,action});await show(page);
    });
  }
  for(const [agent,deviceId,capability,action] of (await api('scopes')).scopes){
    const row=el(panel,'article',[agent,deviceId,capability,action].join(' / ')+' ');
    button(row,'撤销',async()=>{await api('revoke',{agent,deviceId,capability,action});await show(page);say('已撤销')});
  }
}
$('#login').onsubmit=e=>{e.preventDefault();key=$('#token').value.trim();$('#token').value='';task(()=>show('设备'))};
if(location.hash.startsWith('#demo=')){
  key=location.hash.slice(6);history.replaceState(null,'','/');
  task(()=>show('设备'));
}
