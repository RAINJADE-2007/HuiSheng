'use strict';
const $=id=>document.getElementById(id);
const state={track:2,mode:'local',empty:false,question:'',previous:'',role:'',view:'profile'};
const personalTracks=[2,3,5,6];
let config={},current=null,busy=false,dialogBusy=false,revisionNotice=0;
let seatToken='';
const syncChannel='BroadcastChannel' in window?new BroadcastChannel('huisheng-revision'):null;
function el(tag,cls='',...nodes){
  const n=document.createElement(tag); if(cls)n.className=cls;
  for(const v of nodes)if(v!=null)n.append(v);
  return n;
}
function btn(text,handler,cls='',glyph=''){
  const b=el('button',cls);b.type='button';
  if(glyph)b.append(icon(glyph));
  if(text)b.append(text);
  b.onclick=handler;
  return b;
}
const box=(...kids)=>el('div','box',...kids);
const row=(...kids)=>el('div','row',...kids);
const hint=t=>el('p','hint',t);
const strong=t=>el('strong','',t);
function invalidate(){
  revisionNotice++;
  current=null;
  for(const id of ['actions','result','trace','provider','message'])$(id).replaceChildren();
  if($('panel').open&&!dialogBusy)$('panel').close();
  paintScene(state.track);
  reportError(Error('其他页面已更改资料。请重新读取最新记录。'));
}
function input(label,value='',max=140,placeholder=''){
  const f=el('input');f.type='text';f.maxLength=max;f.placeholder=placeholder;f.value=value;
  f.setAttribute('aria-label',label);f.autocomplete='off';return f;
}
function select(label,list,value){
  const f=el('select'); f.setAttribute('aria-label',label);
  list.forEach(x=>f.add(new Option(x,x,false,x===value)));return f;
}
function field(label,control){
  return el('label','field',el('span','fieldLabel',label),control);
}
function onEnter(field,fn){
  field.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();fn();}};
}
function popup(title,body,buttons=[]){
  $('panelTitle').textContent=title;$('panelError').textContent='';
  $('panelBody').replaceChildren(...body);
  $('panelFoot').replaceChildren(...buttons);
  if(!$('panel').open)$('panel').showModal();
  $('panelBody').scrollTop=0;
}
function closePanel(){if(!dialogBusy)$('panel').close();}
function ask(title,desc,label,fn,danger=false){
  popup(title,[el('p','',desc)],[
    btn('取消',closePanel,'quiet'),btn(label,fn,danger?'destructive':'primary')]);
}
function reportError(e){
  const msg=e.name==='AbortError'?'请求超时，未显示旧回答。请刷新核对结果。':e.message||'暂时无法连接本机服务。';
  const stale=state.track===4&&state.role==='阿岚'&&/页面已过时|其他页面已更改资料/.test(msg);
  const tip=stale?msg+' 若要取消送审，请重新读取。已收录的消息请点“撤回工作摘录”。':msg;
  if($('panel').open){$('panelError').textContent=tip;return;}
  $('message').replaceChildren(el('span','',tip),btn('重新读取',()=>load(),'small'));
  $('message').className='warning';
}
async function api(path,data){
  const timer=new AbortController();
  const timeout=setTimeout(()=>timer.abort(),65000);
  try{
    const headers=data?{'Content-Type':'application/json'}:{};
    if(seatToken)headers['X-Seat']=seatToken;
    const r=await fetch(path,{method:data?'POST':'GET',headers,
      body:data?JSON.stringify(data):undefined,signal:timer.signal,cache:'no-store'});
    if(!r.headers.get('Content-Type')?.includes('application/json'))throw Error('本机服务响应异常，请重新启动演示。');
    const res=await r.json();
    if(!r.ok){
      const error=Error(res.error||'请求失败，请刷新后重试。');
      error.status=r.status;throw error;
    }
    return res;
  }catch(e){if(e instanceof TypeError)throw Error('未连接到演示服务。请检查本机启动窗口。');throw e;}
  finally{clearTimeout(timeout);}
}
function header(){
  const [name,title,desc,scene]=tracks[state.track-1];
  $('code').textContent='T'+state.track+'　/　'+name;
  $('title').textContent=title;$('desc').textContent=desc;$('scene').textContent=scene;
  $('networkLabel').textContent=config.novice?'独立档案':state.mode==='cloud'?'MemoraX 在线':'本机演示';
  if(config.meeting)$('networkLabel').textContent='交接会 · '+config.locked;
  if(config.novice&&state.track===2){
    $('title').textContent='从今天认识你';
    $('desc').textContent='这份学习档案从空白开始。你选好要记住的事，洄声再安排练习。';
  }
  $('network').classList.toggle('online',state.mode==='cloud');
  $('toggle').setAttribute('aria-checked',String(!state.empty));
  $('toggle').lastElementChild.textContent=state.empty?'空实现 · 已关闭':'记忆已开启';
  $('reset').hidden=!!config.locked||config.persistent||!!config.novice||!!config.hasFirst;
  $('trial').hidden=!config.trial;
  $('allScenes').hidden=!!config.locked;
  $('reload').hidden=state.empty;
  $('compare').hidden=state.empty;
  document.querySelector('.subhead small').textContent=config.locked?'固定身份':config.novice?'独立档案':'按 1 – 7 切换';
  $('privacy').textContent=(config.protected?'当前账户保护存档。打开时有临时工作副本。':config.persistent?'本机明文存档。':'退出后清理临时记录。')+
    (config.locked?'身份已由服务端锁定。':'只用虚构资料演示。');
  $('foot').textContent=state.mode==='cloud'?'联网仅检索已授权样本，不上传提问。':'本机模式不向平台发送提问。';
  [...$('nav').children].forEach(b=>{
    b.setAttribute('aria-current',String(+b.dataset.t===state.track));
    b.hidden=!!config.novice&&!personalTracks.includes(+b.dataset.t);
  });
}
function showBusy(flag){
  busy=flag;$('busy').hidden=!flag;
  $('workspace').setAttribute('aria-busy',String(flag));
  $('busyText').textContent=state.mode==='cloud'&&!state.empty?'正在核对云端来源，请稍候…':'正在检索…';
  for(const id of ['nav','actions','result','trace','provider','toggle','reload','reset','trial','network','help','guide','allScenes','compare']){
    $(id).inert=flag;
  }
}
async function load(action='show',more={}){
  if(busy)return;
  const saving=action!=='show';
  const revision=revisionNotice;
  const payload={track:state.track,mode:state.empty?'empty':state.mode,role:state.role,question:state.question,
    previous:state.previous,action,version:current?.version||'',...more};
  if(!payload.anchor&&current?.anchor&&payload.track===3&&current.question===payload.question&&
      ['lens','reload','compare','erase'].includes(action))payload.anchor=current.anchor.ref;
  if(action==='reset')Object.assign(state,{track:2,mode:'local',empty:false,role:'',question:'',previous:'',view:'profile'});
  header();showBusy(true);
  $('message').replaceChildren();$('message').className='';
  if(!saving||state.mode==='cloud'||action==='reset'){
    for(const id of ['actions','result','trace','provider'])$(id).replaceChildren();
  }
  if($('panel').open){dialogBusy=true;$('panelFoot').inert=true;$('panelError').textContent='正在处理…';}
  try{
    const data=await api('/demo',payload);
    if(action==='switch_book'||!!config.novice!==!!data.novice){
      config=await api('/settings');
      Object.assign(state,{track:2,mode:'local',empty:false,role:'',question:'',previous:'',view:'profile'});
    }
    if($('panel').open)$('panel').close();
    if(saving&&data.version!==payload.version)syncChannel?.postMessage(data.version);
    if(revision!==revisionNotice){invalidate();return;}
    current=data;state.track=data.track;state.role=data.role;
    state.question=data.question;state.previous=data.topic||'';
    paintScene(state.track,data.scene);header();render(data);
    if(data.notice&&$('message').getBoundingClientRect().top<0)$('message').scrollIntoView({block:'center'});
  }catch(e){
    if(!saving||state.mode==='cloud'||e.status!==400||action==='reset'||/页面已过时/.test(e.message)){
      current=null;
      for(const id of ['result','trace','provider'])$(id).replaceChildren();
      if($('panel').open)$('panel').close();
      $('actions').replaceChildren(hint('本次没有展示任何旧记录。可以重新读取或手动切换记忆来源。'));
    }
    reportError(e);
  }finally{
    dialogBusy=false;$('panelFoot').inert=false;
    showBusy(false);
  }
}
function visit(t,question=''){
  if(busy||dialogBusy||config.locked&&t!==4||config.novice&&!personalTracks.includes(t))return;
  if($('panel').open)closePanel();
  Object.assign(state,{track:t,question,previous:'',role:t===4?(config.locked||'新成员'):t===7?'产品':'',view:'profile'});
  const active=$('nav').querySelector('[data-t="'+t+'"]');
  if(active&&innerWidth<920)active.scrollIntoView({block:'nearest',inline:'center'});
  paintScene(t);
  window.scrollTo({top:0,behavior:'instant'});
  load();
}
function switchMode(mode){
  closePanel();state.mode=mode;state.empty=false;state.previous='';state.view='profile';
  state.question='';load();
}
function ended(){
  if($('panel').open)$('panel').close();
  current=null;
  document.body.replaceChildren(el('main','layout',el('section','box',
    el('h2','','洄声已结束'),el('p','','可以关闭这个标签页了。'))));
  syncChannel?.close();
}
async function finish(){
  if(dialogBusy)return;
  $('panelFoot').inert=true;dialogBusy=true;
  try{
    const version=current?.version||(await api('/revision')).version;
    await api('/close',{action:'close',version});
    syncChannel?.postMessage('exit');ended();
  }catch(e){$('panelFoot').inert=false;reportError(e);}
  finally{dialogBusy=false;}
}
function switchBook(){
  const back=!!config.novice;
  ask(back?'回到演示档案？':'打开独立学习档案？',
    '本机同一个服务的所有窗口一起切换。两份记录分别保存，互不覆盖。'+(config.persistent?'下次可重开。':'关闭服务后清理。'),
    back?'回到演示档案':'进入独立档案',()=>load('switch_book',{value:back?'sample':'first'}));
}
function modeDialog(){
  if(config.meeting){
    if(config.host)meetingPanel();
    else popup('本机交接会',[strong('当前席位 · '+config.locked),hint('只有主持人可以分发或撤销本次席位。关闭页面即可离开。')],[btn('知道了',closePanel,'primary')]);
    return;
  }
  if(config.novice){
    popup('独立学习档案',[hint('从空白开始，只有你在当前设备上主动写下的资料。离开时保留这份档案，随时可以回来。'),
      btn('回到演示档案',switchBook,'outline')],[btn('结束本次演示',()=>ask('结束本次演示？',config.persistent?'本机存档保留。':'两份临时档案都会清理。','确认结束',finish,true),'ghost danger'),btn('完成',closePanel,'quiet')]);
    return;
  }
  const controls=[
    btn('本机演示',()=>switchMode('local'),state.mode==='local'?'primary':'quiet','book'),
    hint('只查当前设备的 SQLite。可以录入、更正和删除虚构资料。'),
  ];
  if(config.cloud){
    controls.push(btn('MemoraX 在线',()=>switchMode('cloud'),state.mode==='cloud'?'primary':'quiet','water'),
      hint('通过官方服务检索预先授权的虚构资料，核对主体、会话与原文。选择题和裁决保存在本机。检索失败时不会自动切回本机。'));
  }else{
    controls.push(strong('联网入口未开启'),hint('打开「洄声·联网演示」可检查已准备的云端样本。当前窗口不会读取密钥。'));
  }
  controls.push(hint('用页面上的记忆开关做空实现对照。关闭只影响检索，不会删除记录。'));
  if(!config.locked)controls.push(btn(config.hasFirst?'继续独立档案':'从零开始一份学习档案',switchBook,'outline'));
  const buttons=[btn('完成',closePanel,'quiet')];
  if(!config.locked)buttons.unshift(btn('结束本次演示',()=>ask('结束本次演示？',
    '将关闭本机服务和本次演示的全部页面。'+(config.persistent?'指定存档保留。':'本次临时记录将清理。')+'云端副本和已导出文件不受影响。',
    '确认结束',finish,true),'ghost danger'));
  popup('选择记忆来源',controls,buttons);
}
function showChecklist(d,version,note=''){
  const label=(d.mode==='cloud'?'MemoraX 在线':'本机演示')+' · '+d.completed+' / '+d.checks.length+' 项已见差异';
  const body=[strong(label)];
  if(note)body.push(hint(note));
  if(d.tested){
    body.push(el('div','checkHeader',strong(d.inspected+' 项同时通过整体与逐条检查'),hint('共检查 '+d.tested+' 条引用。每次只拿掉一条，观察任务、回答或两者均不变。')));
  }else body.push(hint('打开任一场景后，可用「同题对照」检查当前问题。每项只保留最近一次结果，修改存档后清空。'));
  const list=el('div','auditList');
  for(const r of d.checks){
    const item=btn('',()=>visit(r.track),'guideRow');
    const has=r.task+r.wording+r.unchanged>0;
    const ok=has?r.complete:r.state==='已见差异';
    const stats=has?'任务改变 '+r.task+'　仅回答改变 '+r.wording+'　均未变 '+r.unchanged:
      r.hits!=null?'引用 '+r.hits+' → '+r.without_hits+' 条　'+r.duration+' ms':'';
    const detail=el('div','',el('div','spread',strong(r.title),el('span','auditStatus',r.state)));
    if(stats)detail.append(hint(stats));
    item.append(el('span','badge'+(ok?'':' passive'),'T'+r.track),detail);
    list.append(item);
  }
  body.push(list,hint('通过条件为来源完整、空检索改变任务，且至少一条单独移除也改变任务。结果只针对当前存档，不代表官方评分。'));
  const actions=[btn('关闭',closePanel,'quiet'),btn('导出核验统计',()=>saveFile('洄声-现场核验.json',JSON.stringify(d,null,2),'application/json'),'outline')];
  if(!config.locked&&!config.novice)actions.push(btn('逐条核验七项',()=>{
    const remote=d.mode==='cloud';
    popup('逐条核验七个场景？',[
      strong(remote?'将读取 MemoraX，可能消耗查询配额':'只在本机运行，不连接外部服务'),
      hint('按顺序使用当前存档、默认身份和默认问题，清空本模式的旧统计。不会写入、删除或修改记忆。'),
      el('p','',remote?'通常需要 7 次查询，有现场记忆时还要核对新来源。空检索和单条移除均在本机进行，不上传你的提问。':'比较正常检索和空检索，再依次屏蔽每条引用。导出的统计不包含问题和原文。')
    ],[btn('返回',()=>showChecklist(d,version),'quiet'),btn('开始逐条核验',()=>runChecks(d.mode,version),'primary')]);
  },'primary'));
  popup('现场验收清单',body,actions);
}
async function runChecks(mode,version){
  if(dialogBusy||busy||current?.version!==version)return;
  dialogBusy=true;
  let stop=false,finished=0,report;
  const label=strong('即将读取'),track=el('progress'),status=hint('可以随时停止。正在进行的一次检查会先完成。');
  label.setAttribute('role','status');
  track.max=7;track.value=0;track.setAttribute('aria-label','已检查场景');
  const cancel=btn('本项结束后停止',()=>{stop=true;cancel.disabled=true;status.textContent='等待当前检查完成…';},'outline');
  popup('逐条核验', [label,track,status],[cancel]);
  $('close').disabled=true;
  try{
    report=await api('/demo',{action:'audit_start',track:2,mode,version});
    for(const item of report.checks){
      if(stop)break;
      if(current?.version!==version)throw Error('存档已更新。');
      label.textContent='T'+item.track+'　'+item.title+'　·　'+(finished+1)+' / 7';
      report=await api('/demo',{action:'audit',track:item.track,mode,version});
      track.value=++finished;
    }
    if(current?.version!==version)throw Error('存档已更新。');
    showChecklist(report,version,finished===7?'已完成本次七项检查。':'本次已停止，完成 '+finished+' 项。');
  }catch(e){
    try{
      const d=await api('/demo',{action:'checklist',track:2,mode,version});
      if(current?.version!==version)throw Error('存档已更新。');
      showChecklist(d,version,'核验中断。已完成 '+finished+' 项，未完成的项目不计入通过数。');
      reportError(e);
    }catch(_){
      dialogBusy=false;invalidate();
    }
  }finally{dialogBusy=false;$('close').disabled=false;}
}
async function checklist(){
  if(busy||dialogBusy||!current||state.empty)return;
  dialogBusy=true;
  try{
    const version=current.version;
    const d=await api('/demo',{action:'checklist',track:state.track,role:state.role,version,mode:state.mode});
    if(current?.version!==version)throw Error('存档已更新，请重新读取。');
    showChecklist(d,version);
  }catch(e){reportError(e);}finally{dialogBusy=false;}
}
function guide(){
  if(config.meeting){modeDialog();return;}
  if(config.novice){
    popup('从第一天开始',[hint('先在陪伴页介绍自己，选择要记住的目标。之后可以导入项目资料、管理记忆或开始练习。没有预置历史。'),
      btn('回到演示档案',switchBook,'outline')],[btn('关闭',closePanel,'quiet')]);
    return;
  }
  const body=[el('p','',config.locked?'此窗口只展示锁定身份的交接内容。':'先从同一个问题出发，再改变一条记忆，看回答怎样变化。')];
  const route=[
    [2,'比较三次见面','同问「今天学什么」，再试「我回来了，有点累」。'],
    [5,'撤回一条偏好','修改后再次提问，检查新旧引用和撤回回执。'],
    [6,'用练习验证','第一题分别代入两个端点。答对后，下一题会针对另一类错因。'],
    [1,'兑现约定','先留个观星心愿，带回灯油，再向洄声询问航海经历。'],
    [3,'查一项旧决定','查询潮汐计划，追问「上周为什么推迟」。本机还可载入两个月样本。'],
    [4,'换个身份看交接','林舟定场地，阿岚检查设备，林舟复核。新成员与访客分别能看见什么？'],
    [7,'让角色接力','发送交接单，切换接收人。修改裁决后，旧交接单会失效。']
  ];
  for(const [t,name,tip] of route){
    if(config.locked&&t!==4)continue;
    const b=btn('',()=>visit(t),'guideRow');
    b.append(el('span','badge','T'+t),el('div','',strong(name),hint(tip)),icon('right'));body.push(b);
  }
  body.push(hint('演示使用虚构样本。自由输入留在本机。仅启用现场试验并确认后，才会写入已预览的虚构记录。'));
  popup('现场演示路线',body,[...(!state.empty&&current?[btn('查看验收清单',checklist,'outline')]:[]),btn('知道了',closePanel,'primary')]);
}
function trialView(data){
  const info=hint('使用独立的虚构身份。不会改变主场景的画像，也不会上传你的自由输入。');
  const body=[info],buttons=[];
  async function operate(action,extra={}){
    if(dialogBusy)return;
    dialogBusy=true;$('panelFoot').inert=true;
    $('panelError').textContent='正在与 MemoraX 核对，请稍候…';
    try{trialView(await api('/trial',{action,version:data.version,...extra}));}
    catch(e){
      try{trialView(await api('/trial',{action:'status'}));}catch(_){}
      reportError(e);
    }finally{dialogBusy=false;$('panelFoot').inert=false;}
  }
  if(data.state==='new'){
    const choice=select('虚构目标',data.goals,data.goals[0]);
    const confirmation=el('input');confirmation.type='checkbox';
    const publish=btn('写入一条虚构目标',()=>operate('write',{goal:choice.value,consent:confirmation.checked}),'primary');
    publish.disabled=true;confirmation.onchange=()=>publish.disabled=!confirmation.checked;
    body.push(field('选择一条虚构目标',choice),el('label','check',confirmation,
      '我同意向 MemoraX 写入此虚构目标，可能消耗配额。撤回只移除本机引用，云端副本仍可能保留。'));
    buttons.push(publish);
  }else{
    if(data.state==='accepted')body.push(strong(data.waiting?'平台仍在处理，请稍后再查。':'已受理，等待平台确认写入。'));
    if(data.state==='unconfirmed')body.push(strong('未确认平台是否受理。为避免重复，已停止本轮写入。'));
    if(data.state==='erased')body.push(strong('已撤回本机引用，未执行云端删除。'));
    if(data.answer){
      body.push(el('p','',data.question),box(strong('当前回答 · '+data.hits+' 条'),el('p','',data.answer)),
        box(strong('空实现 · '+data.empty_hits+' 条'),el('p','',data.control)));
      if(data.ref)body.push(hint('本次已重开数据库并核对来源 '+data.ref));
      if(data.short_task)body.push(shortLesson(data,params=>operate('grade',params)));
      if(!data.hits&&data.state==='ready')body.push(hint('处理成功，尚未取得可核验的原文。可稍后重新检索。'));
    }
    if(data.state!=='erased')buttons.push(btn('撤回本机引用',()=>operate('erase'),'danger'));
    if(data.state!=='unconfirmed')buttons.push(btn('重开并核验',()=>operate('read'),'primary','reload'));
  }
  popup('MemoraX · 单条核验',body,buttons);
  if(data.feedback)$('panelBody').scrollTop=$('panelBody').scrollHeight;
}
function bootEvents(){
  if(syncChannel)syncChannel.onmessage=e=>{if(e.data==='exit')ended();else if(current?.version!==e.data)invalidate();};
  async function checkFresh(){
    const version=current?.version;
    if(!version||busy||dialogBusy||document.hidden)return;
    try{
      const observed=await api('/revision');
      if(!busy&&current?.version===version&&observed.version!==version)invalidate();
    }catch(e){
      if(!busy&&current?.version===version){invalidate();reportError(e);}
    }
  }
  document.addEventListener('visibilitychange',checkFresh);
  window.addEventListener('pageshow',e=>{if(e.persisted)checkFresh();});
  window.setInterval(()=>{if(config.meeting&&!document.hidden&&!busy&&!dialogBusy&&current)checkFresh();},3500);
  window.setInterval(()=>{if(!config.meeting&&!document.hidden&&!busy&&!dialogBusy&&current)checkFresh();},60000);
  document.querySelectorAll('[data-icon]').forEach(n=>n.append(icon(n.dataset.icon)));
  $('panel').oncancel=e=>{if(dialogBusy)e.preventDefault();};
  $('panel').onclose=()=>{ if(!$('panel')||$('panel').open)return;$('panelBody').replaceChildren();$('panelFoot').replaceChildren();$('panelError').textContent=''; };
  $('close').onclick=closePanel;
  $('toggle').onclick=()=>{if(!busy){state.empty=!state.empty;load();}};
  $('reload').onclick=()=>load('reload');
  $('compare').onclick=()=>{
    const q=$('actions').querySelector('input[aria-label="提问"]');
    if(q&&!q.value.trim()){q.focus();return;}
    load('compare',q?{question:q.comparisonQuestion?.()??q.value.trim()}:{});
  };
  $('reset').onclick=()=>ask('恢复预置样本？','本机演示的现场修改将被清除。独立联网试验和云端记录不受影响。','确认重置',()=>load('reset'),true);
  $('help').onclick=$('guide').onclick=$('allScenes').onclick=guide;$('network').onclick=modeDialog;
  $('trial').onclick=async()=>{try{trialView(await api('/trial',{action:'status'}));}catch(e){reportError(e);}};
  window.addEventListener('keydown',e=>{
    if(e.ctrlKey||e.altKey||e.metaKey||e.isComposing||!$('panel')||$('panel').open||/INPUT|SELECT|TEXTAREA/.test(e.target.tagName))return;
    if(/^[1-7]$/.test(e.key))visit(+e.key);
  });
}
async function boot(){
  bootEvents();
  try{
    if(location.hash.startsWith('#seat=')){
      const ticket=location.hash.slice(6);
      history.replaceState(null,'',location.pathname);
      const d=await api('/seat',{action:'join',ticket});
      seatToken=d.token;
      try{sessionStorage.setItem('hs-seat',seatToken);}catch{}
    }else{
      try{seatToken=sessionStorage.getItem('hs-seat')||'';}catch{}
    }
    config=await api('/settings');
    state.mode=config.mode;
    tracks.forEach(([label,,,,glyph],i)=>{
      if(config.locked&&i!==3)return;
      const b=btn('',()=>visit(i+1),'navLink',glyph);b.dataset.t=i+1;
      b.append(el('span','navLabel',label),el('span','num','T'+(i+1)));$('nav').append(b);
    });
    visit(config.start);
  }catch(e){reportError(e);}
}
boot();
