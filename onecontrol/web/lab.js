'use strict';
const main=document.querySelector('section'), form=document.querySelector('form'), statusLine=document.querySelector('[role=status]');
let token='';
function add(parent,tag,text){
  const n=document.createElement(tag);n.textContent=text;parent.append(n);return n;
}
const stamp=s=>s.slice(0,16).replace('T',' ')+' UTC'+s.slice(-6);
const unit=(v,u)=>v==null?'未知':v+u;
const flag=v=>v==null?'未知':v?'开':'关';
function render({climate:c,feeder:f,days,assets}){
  main.replaceChildren();
  statusLine.textContent='历史快照 · 当前在线状态未核实 · 不会向设备发送指令';
  add(main,'button','重读本地记录').onclick=load;
  add(main,'button','退出').onclick=()=>location.reload();
  const grid=add(main,'div','');grid.className='grid';
  function card(title,row){
    const box=add(grid,'article','');add(box,'h2',title);
    add(box,'p',row?(row.source==='app'?'App 截图':'历史发现')+' · '+stamp(row.at):'待补充');
    return box;
  }
  const air=card('AprilAire · '+c.model,c);
  add(air,'strong',unit(c.degrees,'°')+'　'+unit(c.humidity,'% RH'));
  add(air,'p','供暖 Heat · '+(c.heat??'未知'));
  add(air,'p','加湿 · '+(c.humidifier??'未知'));
  add(air,'p','新风 · '+(c.vent??'未知'));
  add(air,'p','固件 '+c.firmware+' · 未记录目标温度');
  const pet=card(f.label+' · 喂食器',f);
  if(f.low_icon)add(pet,'b','电池图标呈红色 · 请核对供电');
  add(pet,'p',f.planned?'截图时下次计划 '+stamp(f.planned.at)+' · '+f.planned.portions+' 份，执行未核实':'计划未知');
  const latest=days[0]?.entries[0];
  add(pet,'strong',latest?'最近可见记录 '+stamp(latest.at)+' · '+latest.portions+' 份':'暂无可核实记录');
  for(const day of days){
    const d=add(pet,'details','');
    add(d,'summary',day.day+' · '+day.entries.length+' 条 · 合计 '+day.total+' 份');
    for(const e of day.entries)add(d,'p',stamp(e.at)+' · '+e.portions+' 份');
  }
  add(pet,'p','断网时可能出粮但未记录。缺记录不代表漏喂。');
  for(const name of ['KP125M A','KP125M B','C200','C210','myQ']){
    const row=assets.find(a=>a.kind===name);
    const box=card(name,row);
    if(name==='myQ')add(box,'strong','门状态 · '+({open:'开',closed:'关'}[row?.door]??'未知'));
    else if(name.startsWith('KP')){
      add(box,'strong','继电器 '+flag(row?.power)+' · '+unit(row?.watts,' W'));
      add(box,'p','总累计 '+unit(row?.total,' kWh'));
    }else add(box,'p',row?.online==null?'在线状态未知':row.online?'记录时在线':'记录时离线');
  }
}
async function load(){
  try{
    const r=await fetch('/snapshot',{headers:{Authorization:'Bearer '+token},cache:'no-store'});
    if(!r.ok)throw Error(r.status===403?'临时代码无效':'本地记录缺失或格式有误');
    render(await r.json());form.hidden=true;
  }catch(e){main.replaceChildren();statusLine.textContent=e.message;form.hidden=false;token=''}
}
form.onsubmit=e=>{e.preventDefault();const input=form.querySelector('input');token=input.value.trim();input.value='';load()};
