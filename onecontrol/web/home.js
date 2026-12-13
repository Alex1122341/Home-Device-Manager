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
  catch(e){say(e.name==='TimeoutError'?'超时 · 操作未确认，请刷新查看回读':e.message,true)}
  finally{busy=false;document.querySelector('main').inert=false}
}
function button(p,text,fn){
  const b=el(p,'button',text);b.onclick=()=>task(fn);return b;
}
async function api(path,data){
  const r=await fetch('/'+path,{signal:AbortSignal.timeout(path==='phone'?36000:path==='physical'?20000:11000),method:data?'POST':'GET',headers:{Authorization:'Bearer '+key,
    'Content-Type':'application/json'},body:data?JSON.stringify(data):undefined});
  const result=await r.json();
  if(!r.ok)throw Error(r.status+' · '+result.status);
  return result;
}
let room='',focusId='';
const units={power:'电源',brightness:'亮度',volume:'音量',uptime:'运行秒数'};
const display=v=>typeof v==='boolean'?(v?'开启':'关闭'):String(v);
const when=sec=>new Date(sec*1000).toLocaleString('zh-CN',{hour12:false});
function logEvent(e){
  const d=JSON.parse(e.detail||'{}'),row=el(panel,'article');
  el(row,'b',[e.actor||'未登录',e.device,d.agent,d.capability,d.action,d.task].filter(Boolean).join(' / '));
  el(row,'div',[e.operation,e.outcome,'value' in d?'请求 '+display(d.value):'','observed' in d?'回读 '+display(d.observed):''].filter(Boolean).join(' · '));
  el(row,'p',e.created+' UTC  '+(d.commandId||''));
}
async function show(which){
  const access=await api('access');
  const ids=(await api('devices')).devices;
  devices=await Promise.all(ids.map(id=>api('devices/'+id+'/status')));
  page=which;panel.replaceChildren();nav.replaceChildren();
  $('#login').hidden=true;nav.hidden=false;
  for(const title of ['设备','接入','驱动','授权','记录','设置']){
    button(nav,title,()=>{focusId='';room='';return show(title)}).setAttribute('aria-current',String(title===which));
  }
  el(panel,'h1',which==='设备'?'我的家':which==='授权'?'AI 授权':which);
  if(which==='设备'){
    if(location.search==='?live')return physicalHome();
    const summary=el(panel,'div');summary.className='summary';
    const n=devices.filter(d=>d.online).length;
    for(const [count,label] of [[n,'模拟在线'],[devices.length-n,'离线'],[access.pending.length,'待审批']]){
      const b=button(summary,'',()=>show(label==='待审批'?'授权':'设备'));
      el(b,'b',count);el(b,'span',label);
    }
    const rooms=el(panel,'div');rooms.className='rooms';
    for(const name of new Set(['',...devices.map(d=>d.room)])){
      const b=button(rooms,name||'全部',()=>{focusId='';room=name;return show('设备')});
      b.setAttribute('aria-current',String(room===name));
    }
    if(!ids.length)button(panel,'添加首台设备',()=>show('接入'));
    const grid=el(panel,'div');grid.className='grid';
    devices.filter(d=>!room||room===d.room).forEach(d=>card(grid,d));
    button(panel,'刷新',()=>show(page));
  }
  if(which==='接入')await connect();
  if(which==='授权')await grants(access);
  if(which==='驱动')for(const d of devices)driver(d);
  if(which==='记录')for(const e of (await api('events')).events)logEvent(e);
  if(which==='设置'){
    el(panel,'p','本机 SQLite · 令牌仅保存在当前页面内存中。真实 iPhone 只读检查需已信任 USB 连接。');
    button(panel,'退出',()=>location.reload());
  }
}
function card(grid,d){
  const box=el(grid,'article'),deviceId=d.deviceId;
  el(box,'div',d.room+' / '+(d.online?'模拟在线':'离线 · 上次读数')).className='tag';
  const title=button(box,names[deviceId],async()=>{focusId=focusId===deviceId?'':deviceId;await show(page)});
  title.className='device';el(box,'small',deviceId);
  if(focusId===deviceId)el(box,'p','设备详情 · 本地模拟 / '+d.capabilities.map(c=>units[c.name]).join('、'));
  el(box,'p','最近回读 '+(d.lastSeen?d.lastSeen+' UTC':'暂无'));
  for(const c of d.capabilities){
    el(box,'strong',units[c.name]+' · '+display(c.value));
    let input;
    if(c.access==='read-write'&&c.name!=='power'){
      input=field(box,'目标 '+units[c.name],c.value);input.type='number';input.min=0;input.max=100;
    }
    const action=c.access==='read'?'get':'set';
    button(box,action==='get'?'读取':input?'应用':c.value?'关闭':'打开',async()=>{
      const cmd={version:1,commandId:crypto.randomUUID(),deviceId,capability:c.name,action};
      if(action==='set')cmd.value=input?input.valueAsNumber:!c.value;
      say('已请求 · 等待回读');const r=await api('commands',cmd);
      if(r.result.status!=='verified')throw Error('尚未确认');
      await show('设备');say('模拟回读已确认 · '+units[c.name]+' '+display(r.result.observed.value));
    }).disabled=!d.online;
    el(box,'hr');
  }
  const detail=el(box,'details');el(detail,'summary','档案与维护');
  const roomName=field(detail,'房间',d.room),note=field(detail,'维护备注',d.maintenance);
  button(detail,'保存',async()=>{await api('passport',{deviceId,room:roomName.value,maintenance:note.value});room='';await show('设备')});
  button(detail,d.online?'模拟断线':'恢复连接',async()=>{await api('connectivity',{deviceId,online:!d.online});await show(page)});
}
async function connect(){
  el(panel,'p','仅注册模拟设备。真实网络候选需在本机单独验证。');
  const box=el(panel,'article');
  const available=Object.keys(names).filter(id=>!devices.some(d=>d.deviceId===id));
  for(const id of available)button(box,names[id],async()=>{
    box.replaceChildren();el(box,'h2','确认模拟目标 · '+id);
    el(box,'p','确认后将模拟配网、配对并读取状态。');
    button(box,'确认接入',async()=>{await api('register',{deviceId:id});room='';await show('设备');say(id+' · 模拟配对完成')});
    button(box,'取消',()=>show('接入'));
  });
  if(!available.length)el(box,'p','全部模拟设备已添加');
  button(panel,'检查已信任的 USB iPhone',async()=>{
    const r=(await api('phone',{})).observation;
    say(r.consistent?'USB 只读 · '+r.second.model+' / iOS '+r.second.system:'未确认连接，请检查 USB 与手机信任状态',!r.consistent);
  });
  const rows=(await api('candidates')).candidates;
  el(panel,'h2','局域网公告 · '+rows.length+' 条');
  el(panel,'p',rows.length?'同一设备可能提供多项服务。以下仅为发现记录，未配对、不可控制。':'暂无记录。运行 LanDemo.cmd 并选择已授权的网卡后，回到「接入」查看。');
  for(const c of rows){
    const box=el(panel,'article');
    const hint=c.protocol==='TP-Link'?(c.service==='Kasa Outlet'?'智能插座 · 型号和地址匹配，未读取开关':'摄像头 · 型号和地址匹配，未访问视频'):/Outlet|WeMo/.test(c.service)?'插座或开关候选':/Camera|ONVIF|Doorbell/.test(c.service)?'摄像头或视频设备候选':c.service==='RTSP'?'媒体服务，设备类型待确认':'设备类型待确认';
    el(box,'h2',c.model==='unreported'?c.service:c.model);
    el(box,'p',hint+' · '+c.protocol+' / '+c.service);
    el(box,'p','上次发现 '+c.lastSeen+' UTC');
  }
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
async function grants(access){
  const state=el(panel,'article');
  el(state,'h2',access.paused?'AI 已暂停':'本机网关 · 可用');
  el(state,'p','暂停立即阻止新调用，清除待审批和未用批准。手动控制仍可用。');
  button(state,access.paused?'恢复 AI':'暂停全部 AI',async()=>{
    await api('pause',{paused:!access.paused});await show(page);
  });
  button(state,'刷新审批',()=>show(page));
  for(const p of access.pending){
    const a=el(panel,'article');
    el(a,'h2',p.agent+' · '+p.command.deviceId+' · '+display(p.command.value)+'电源');
    el(a,'p',p.id+' · 截止 '+when(p.until)+'。批准后由原客户端重发同一请求。');
    for(const allow of [true,false])button(a,allow?'批准一次':'拒绝',async()=>{
      await api('decision',{agent:p.agent,id:p.id,allow});await show(page);
    });
  }
  const box=el(panel,'article');
  const agent=field(box,'Agent 名称','helper');
  const people=access.identities.filter(a=>a.active).map(a=>a.name);
  const select=field(box,'选择身份',people[0]||'',people);
  button(box,'创建身份',async()=>{
    const r=await api('agents',{agent:agent.value});
    el(select,'option',agent.value);select.value=agent.value;
    const token=field(box,'一次性显示的令牌',r.token);token.readOnly=true;token.select();
  });
  el(box,'p','只读和写入分别授权。期限不超过身份剩余时间。');
  const choices=devices.flatMap(d=>d.capabilities.flatMap(c=>(c.access==='read'?['get']:['get','set']).map(a=>[d.deviceId,c.name,a].join(' / '))));
  const ttl=field(box,'授权时长','15 分钟',['15 分钟','1 小时','24 小时']);
  const seconds=()=>[900,3600,86400][ttl.selectedIndex];
  if(choices.length){
    const scope=field(box,'权限',choices[0],choices);
    button(box,'授予权限',async()=>{
      const [deviceId,capability,action]=scope.value.split(' / ');
      await api('grant',{agent:select.value,deviceId,capability,action,ttl:seconds()});await show(page);
    });
  }
  for(const [agent,deviceId,capability,action,end] of (await api('scopes')).scopes){
    const row=el(panel,'article',[agent,deviceId,capability,action,when(end)].join(' / ')+' ');
    button(row,'撤销',async()=>{await api('revoke',{agent,deviceId,capability,action});await show(page);say('已撤销')});
  }
  const diag=el(box,'details');el(diag,'summary','Windows · 只读诊断');
  const labels={core:'Core 运行状态',storage:'程序盘剩余空间'};
  for(const name of Object.keys(labels)){
    button(diag,'允许读取'+labels[name],async()=>{
      await api('diagnostic-access',{agent:select.value,ttl:seconds(),allow:true,task:name});await show(page);
    });
  }
  for(const [agent,name,end] of access.diagnostics){
    const row=el(panel,'article',agent+' · '+labels[name]+' / '+when(end));
    button(row,'撤销诊断',async()=>{await api('diagnostic-access',{agent,ttl:900,allow:false,task:name});await show(page)});
  }
  for(const a of access.identities){
    const row=el(panel,'article');
    el(row,'b',a.name+' · '+(!a.active?'已停用':access.paused?'已暂停':Date.now()/1000-a.last<60?'近期在线':'无近期请求'));
    el(row,'p','最近请求 '+(a.last?when(a.last):'暂无')+' · 到期 '+when(a.expires));
    if(a.active)button(row,'停用身份',async()=>{await api('disable',{agent:a.name});await show(page)});
  }
}
$('#login').onsubmit=e=>{e.preventDefault();key=$('#token').value.trim();$('#token').value='';task(()=>show('设备'))};
if(location.hash.startsWith('#demo=')){
  key=location.hash.slice(6);history.replaceState(null,'','/');
  task(()=>show('设备'));
}

async function physicalHome(){
  const {items}=await api('physical',{});
  el(panel,'p','真实设备 · 本次局域网发现 '+items.length+' 台 · 重启 TapoHome 可重新发现');
  const grid=el(panel,'div');grid.className='grid';
  for(const item of items){
    const box=el(grid,'article');
    const name=item.model+' · '+item.suffix;
    el(box,'h2',name);
    if(item.reason){el(box,'p',item.reason);continue}
    const info=el(box,'div'),controls=el(box,'div');
    let timer;
    const history=el(box,'details');el(history,'summary','本次用电记录 · 最近 120 次');
    const samples=el(history,'div');
    function draw(v){
      info.replaceChildren();
      el(info,'strong',display(v.power)+' · '+(v.watts??'—')+' W');
      el(info,'p','今日 '+(v.today??'—')+' kWh · 本月 '+(v.month??'—')+' kWh');
      el(info,'p','上次回读 '+when(v.at));
      samples.prepend(Object.assign(document.createElement('p'),{textContent:when(v.at)+' · '+(v.watts??'—')+' W'}));
      if(samples.childElementCount>120)samples.lastChild.remove();
    }
    item.history.forEach(draw);
    async function query(extra={}){
      controls.replaceChildren();
      const v=await api('physical',{id:item.id,request:crypto.randomUUID(),...extra});
      if(v.at)draw(v);
      if(v.status!=='verified'){
        clearInterval(timer);timer=null;watch.textContent='每 30 秒监测';
        say(name+' · '+v.status+' · 未确认，请先核对状态',true);return;
      }
      if(v.ticket&&!timer){
        const action=v.power?'断电':'通电';
        button(controls,'确认'+action,async()=>{
          if(confirm(name+' 将立即'+action+'。请核对插座和负载，确认可安全操作。'))await query({power:!v.power,ticket:v.ticket});
        });
        el(controls,'p','操作许可 30 秒内有效，仅一次');
      }
      say(name+' · 已回读 '+display(v.power));
    }
    button(box,'读取状态与用电',()=>query());
    const watch=button(box,'每 30 秒监测',async()=>{
      if(timer){clearInterval(timer);timer=null;watch.textContent='每 30 秒监测';return}
      watch.textContent='停止监测';
      async function tick(){
        if(!box.isConnected||document.hidden){clearInterval(timer);timer=null;watch.textContent='每 30 秒监测';return}
        try{await query()}catch(e){clearInterval(timer);timer=null;watch.textContent='每 30 秒监测';throw e}
      }
      timer=setInterval(()=>{if(!busy)task(tick)},30000);
      await tick();
    });
  }
}
