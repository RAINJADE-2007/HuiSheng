'use strict';
function render(data){
  for(const id of ['actions','result','trace','provider'])$(id).replaceChildren();
  if(state.empty){
    $('message').className='info';
    $('message').replaceChildren(icon('shield'),el('span','','空实现对照 · 保持问题和数据不变，本次检索返回零条记忆。'));
  }else if(data.trace.pending_live){
    $('message').className='warning';
    $('message').replaceChildren(icon('shield'),el('span','','现场记录的写入任务已处理，但还没有取回可核对的原文。当前结果不引用它。可以稍后重读，无需再次发送。'),
      btn('只重读，不重发',()=>load(),'small'));
  }else if(data.trace.remote.some(batch=>batch.sources===0)){
    $('message').className='warning';
    $('message').replaceChildren(icon('shield'),el('span','','部分云端样本没有返回可核验的原文，未用本地资料补齐。请检查样本和网络。'),btn('重新读取',()=>load(),'small'));
  }else if(data.notice){
    $('message').className='success';
    $('message').replaceChildren(icon('tick'),el('span','',data.notice));
  }
  if(data.track===2||data.track===3)searchBar(data);
  switch(data.track){
    case 1: storyView(data);break;
    case 2: timeView(data);break;
    case 3: notesView(data);break;
    case 4: case 7: teamView(data);break;
    case 5: manageView(data);break;
    case 6: practiceView(data);break;
  }
  if(config.trial&&state.mode==='cloud'&&!state.empty&&
    (data.track!==4||data.role==='林舟')&&(data.track!==7||data.role==='调研')){
    $('actions').append(el('div','liveBar',btn('管理现场记忆',()=>openMoment(),'small','plus'),
      hint(data.trace.live?.length?'已核对本场新来源 · 可在这里撤回本机使用权':'虚构资料 · 预览后再决定是否写入')));
  }
  showTrace(data.evidence,data.track===2&&!data.novice?'第 30 天的依据':'本次引用');
  if(data.comparison)showComparison(data);
  if(data.lens)showLens(data);
  const trace=data.trace;
  const extra=trace.remote.reduce((sum,s)=>sum+s.matched,0);
  const report=el('details','process');
  const s=el('summary','',icon('shield'),trace.provider+' · '+trace.duration+' ms',el('span','', '检索过程'),icon('down'));
  const flow=el('div','flow');
  for(const [k,v] of [
    ['01　选择来源',trace.provider],
    ['02　核对范围',data.role||'当前私聊'],
    ['03　筛选依据',state.empty?'不读取内容':trace.remote.length?extra+' 条原文通过核验':'有效来源与话题边界'],
    ['04　生成回答',data.evidence.length+' 条引用']]){
    flow.append(el('div','',hint(k),strong(v)));
  }
  report.append(s,flow);
  if(trace.remote.length)report.append(hint('核对远端主体、会话编号和原文，再按时间、权限和撤回状态选取事实。一条原文可含多条事实。未上传本次输入。'));
  if(trace.blocked)report.append(hint('已按话题边界隐藏部分记录。'));
  $('provider').append(report);
}
function verifiedSource(c){
  const label=el('div','sourceRef',hint('公开资料转述 · '+c.scope+' · 日期指'+c.label+' · 发布于 '+c.published));
  const a=el('a','publicLink','核对校方原文《'+c.title+'》');
  const u=new URL(c.url);
  if(u.protocol==='https:'&&['news.xmu.edu.cn','www.scut.edu.cn','yjs.dgut.edu.cn'].includes(u.hostname)){
    a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';a.referrerPolicy='no-referrer';label.append(a);
  }
  return label;
}
async function previewReference(d,onData){
  if(dialogBusy||!current||d.version!==current.version)return;
  dialogBusy=true;$('panelFoot').inert=true;
  try{
    const r=await api('/demo',{track:d.track,mode:'local',role:d.role,action:'reference_preview',version:d.version});
    if(current?.version!==r.version)throw Error('请先重新核对本机档案。');
    onData(r);
  }catch(e){reportError(e);}
  finally{dialogBusy=false;$('panelFoot').inert=false;}
}
function referencePicker(d){
  previewReference(d,({cases})=>{
    const options=cases.map(it=>it.scope);
    const chooser=select('公开案例单位',options,options[0]);
    const view=el('section','publicCase');view.setAttribute('aria-live','polite');
    const consent=el('input');consent.type='checkbox';
    const add=btn('收录这一条',()=>{
      if(!consent.checked)return;
      const item=cases[chooser.selectedIndex];
      load('archive_case',{public_case:item.code,consent:true,question:item.day+' '+item.scope+' 当时如何安排？'});
    },'primary');
    consent.onchange=()=>{add.disabled=!consent.checked;};
    function show(){
      consent.checked=false;add.disabled=true;
      const item=cases[chooser.selectedIndex];
      view.replaceChildren(strong(item.day+' · '+item.label+' · '+item.person),
        el('p','',item.value+'。'),hint('当时背景　'+item.reason),verifiedSource(item));
    }
    chooser.onchange=show;show();
    popup('对照往年的校方安排',[hint('三份公开资料的人工转述。收录后才进入往届查询和交接单，仅作参考，不能更改本届决定。打开校方原文会访问外部网站。'),
      field('选一份公开资料',chooser),view,
      el('label','check',consent,'我同意把这份转述加入本机交接档案，允许其他社团席位查看。')],
      [btn('取消',closePanel,'quiet'),add]);
  });
}

function showTrace(records,label='本次引用'){
  const trace=$('trace');trace.replaceChildren();
  const top=el('div','traceHead',el('h3','',label,el('span','count',String(records.length))),hint(records.length?'展开查看原文与出处':'本次没有引用历史'));
  if(current?.evidence===records&&records.length&&!state.empty)
    top.replaceChildren(top.firstChild,btn('组合核对',()=>combineSources(current),'small','link'));
  trace.append(top);
  records.forEach((r,i)=>{
    const d=el('details','evidence');
    d.id='source-'+i;
    const s=el('summary','',el('span','ordinal',String(i+1).padStart(2,'0')),strong(r.kind),
      el('span','sourceName',r.source),el('span','sourceOwner',r.author+' · '+r.day),icon('down'));
    const src=el('div','sourceDetail',el('p','quote',r.content));
    if(r.extra?.reason)src.append(hint('理由　'+r.extra.reason));
    if(r.kind==='往届决议')src.append(hint((r.extra.scope?r.extra.scope+' · ':'')+(r.citation?'执行或通知单位　':'当时决策人　')+r.extra.person+'　·　收录人　'+r.author+'　·　不作为本届裁决'));
    if(r.citation)src.append(verifiedSource(r.citation));
    if(r.extra?.cause)src.append(hint('错因　'+r.extra.cause));
    if(r.extra?.format){
      const x=r.extra,format={md:'Markdown',csv:'CSV',chat:'聊天导出',log:'分日聊天'}[x.format];
      src.append(hint([format,'第 '+x.line+(x.end>x.line?'–'+x.end:'')+' 行',x.clock,'作者 '+x.speaker,x.tag&&'代号 '+x.tag,x.place,x.inferred?'类型由规则判断':'类型由文件指定'].filter(Boolean).join('　·　')));
    }
    if(r.extra?.step&&/^\d{4}-\d{2}-\d{2}$/.test(r.extra.step))src.append(hint('实际操作日期　'+r.extra.step+' · 日志按演示日归档'));
    src.append(hint((r.origin||'本机')+'　·　来源编号 '+r.ref));
    if(r.parents?.length)src.append(hint('依赖来源　'+r.parents.join(' / ')));
    if(current?.evidence===records&&!state.empty)
      src.append(btn('试着拿掉这一条',()=>load('lens',{ref:r.ref}),'small','link'));
    if(state.track===3&&!state.empty){
      const pivots=el('div','chips',hint('以这条的日期追问'));
      for(const [label,q] of [['此前','这之前的决定'],['同一天','同一天还有哪些记录'],['之后','这之后的进展']])
        pivots.append(btn(label,()=>load('show',{question:q,previous:r.topic||current.topic,anchor:r.ref}),'chip'));
      src.append(pivots);
    }
    if(state.track===3&&state.mode==='local'&&!state.empty)
      src.append(btn('撤回这条资料',()=>eraseRecord(r),'small danger','trash'));
    d.append(s,src);trace.append(d);
  });
}
function showLens(d){
  const a=d.lens;
  const caption=a.answer_changed?'回答有变化':'回答相同';
  const head=el('div','spread',el('h2','', '暂时拿掉「'+a.kind+'」'),btn('收起对照',()=>area.remove(),'small'));
  const area=el('section','box comparison',head,hint('同一次读取，单独屏蔽这条事实和依赖它的记录。存档未改动。'),
    el('div','pair',el('div','withData',strong('原来 · '+a.base+' 条引用'),el('p','',d.answer)),
      el('div','withoutData',strong('暂时屏蔽 · '+a.remaining.length+' 条引用'),el('p','',a.answer))),
    strong(caption+' · '+(a.changes.length?a.changes.join('、')+'有变化':'其他已检查结果相同')),
    hint('减少 '+a.lost+' 条引用，另选 '+a.gained+' 条。点击下方来源继续对照。'));
  const list=el('div','chips');
  d.evidence.forEach((r,i)=>{
    const b=btn((i+1)+' '+r.kind,()=>load('lens',{ref:r.ref}),r.ref===a.removed?'primary small':'small');
    b.disabled=r.ref===a.removed;
    list.append(b);
  });
  area.append(list);$('result').prepend(area);
  area.scrollIntoView({block:'nearest'});
}
function locate(i){
  const ref=$('source-'+i);
  if(ref){ref.open=true;ref.scrollIntoView({block:'nearest',behavior:'smooth'});ref.querySelector('summary').focus({preventScroll:true});}
}
function searchBar(d){
  const isBook=state.track===3;
  const i=input('提问',d.signatures?'':d.clue?.terms||(d.thread?d.topic+'有什么记录':d.question.replace(/^只看项目\|[^|]+\|/,'')),d.clue?82:140,isBook?'输入项目名或继续追问':'试试「你还记得我们的约定吗」');
  const submit=q=>{
    if(!q.trim()){i.focus();return;}
    state.question=q.trim();load();
  };
  const shown=i.value;
  const read=()=>d.clue?['循线找',d.clue.when,d.clue.source,i.value.trim()].join('|'):i.value.trim();
  // Keep the full source, time, project, and page for unchanged comparison requests.
  i.comparisonQuestion=()=>i.value===shown?d.question:read();
  const fromBar=()=>i.value.trim()?submit(read()):i.focus();
  onEnter(i,fromBar);
  const search=el('div','searchBox',icon(isBook?'search':'chat'),i,btn(isBook?(d.clue?'找原文':'检索'):'提问',fromBar,'primary',isBook?'search':'send'));
  const bar=el('div','searchBar',search);
  if(!state.empty&&state.mode==='local'){
    bar.append(isBook?btn('导入资料',()=>importForm(d),'outline','plus'):btn('记一笔',rememberForm,'outline','plus'));
  }
  const options=isBook?['潮汐计划有什么记录','上周为什么推迟','后来有什么进展','读书会有什么记录']:
    ['今天学什么','我回来了','我回来了，有点累','今天学什么，这次别用偏好','我卡在哪一步',d.novice?'考前怎么安排':'还记得我们的约定吗'];
  const chips=el('div','chips');
  for(const label of options)chips.append(btn(label,()=>submit(label),label===d.question?'chip chosen':'chip'));
  $('actions').append(bar,chips);
}
function highlight(text,hits){
  const line=el('p','quote');
  const values=typeof hits[0]==='string'?hits:hits.filter(r=>r.source==='私聊').map(r=>r.content.replace(/^(?:叫我|我的目标是|我喜欢|我担心|最新进展是)/,'')).filter(Boolean);
  let pos=0;
  while(pos<text.length){
    const candidates=values.map(v=>[text.indexOf(v,pos),v]).filter(([at])=>at>=0).sort(([a],[b])=>a-b);
    if(!candidates.length){line.append(text.slice(pos));break;}
    const [at,v]=candidates[0];line.append(text.slice(pos,at),el('mark','',v));pos=at+v.length;
  }
  return line;
}
function examForm(d,ref){
  const start=new Date(d.calendar+'T00:00:00Z');
  const day=n=>new Date(start.getTime()+n*86400000).toISOString().slice(0,10);
  const f=input('考试日期');f.type='date';f.min=d.calendar;f.max=day(180);f.value=d.appointment?.date||day(3);
  const change=()=>load('schedule',{ref,value:f.value,consent:true,question:'我回来了'});
  popup('约好考前提醒',[field('考试日期',f),row(...[1,3,7,14].map(n=>btn(n+' 天后',()=>{f.value=day(n);},'chip'))),
    hint('日期只存本机，确认后替换上次的安排。考前 7 天内说「我回来了」时，结合当前目标、偏好和错题安排复习。休息时暂停，改目标或撤回时取消。不会推送消息。')],
    [btn('取消',closePanel,'quiet'),btn('同意并查看安排',change,'primary')]);
}
function chooseUsed(d){
  const q=input('本次问题',d.plain_question||d.question,140,'例如，今天学什么？');
  const choices=['称呼','目标','偏好','牵挂','进展'];
  const rows=choices.map(name=>{
    const check=el('input');check.type='checkbox';check.value=name;
    check.checked=(d.this_time||[]).includes(name);
    return el('label','check',check,name);
  });
  const show=()=>{
    const picked=rows.map(n=>n.querySelector('input')).filter(i=>i.checked).map(i=>i.value);
    const raw=q.value.trim();
    const text=(picked.length?'本次不引用【'+picked.join('、')+'】。':'')+raw;
    if(!raw||text.length>140){$('panelError').textContent='问题和本次暂不引用的项目合计不超过 140 字。请缩短问题。';q.focus();return;}
    load('show',{question:text,previous:''});
  };
  popup('这一次，哪些先不提？',[field('用同一个问题再答一次',q),
    hint('勾选后，三张时间卡和出处都不使用所选画像项。仅作用于这次回答。不会清除记忆、取消授权或解除原有话题边界。'),
    el('div','omitGrid',...rows),hint('这里只控制所选画像项。你自己写进问题的字仍会显示。')],
    [btn('取消',closePanel,'quiet'),btn('按这次选择回答',show,'primary')]);
}
function timeView(d){
  if(d.this_time?.length)$('result').append(el('div','studyPlan','本次回答及页面上的时间对照均暂不引用「'+d.this_time.join('、')+'」。画像未改，下一次提问或练习恢复原设置。'));
  const list=el('div',d.novice?'singleDay':'days');
  for(const [i,s] of d.snapshots.entries()){
    const last=i===d.snapshots.length-1;
    const card=el('article','dayCard card'+(last?' active current':''));
    const day=el('div','dayLabel',el('span','','第 '),strong(String(s.day).padStart(2,'0')),el('span','',' 天'));
    const head=el('div','spread',day,el('span','status',d.novice?'本机独立档案':['初次见面','一周后','当前画像'][i]));
    const show=btn('查看 '+s.evidence.length+' 条引用',()=>{
      showTrace(last?d.evidence:s.evidence,'第 '+s.day+' 天的依据');
      list.querySelectorAll('.dayCard').forEach(c=>c.classList.toggle('active',c===card));
      $('trace').scrollIntoView({block:'nearest',behavior:'smooth'});
    },'textButton','link');
    let option=el('span','policy',s.policy==='主动暂停'?'暂停追问':'');
    if(i===0&&state.mode==='local'&&!state.empty)option=btn('介绍自己',()=>introForm(),'textButton','plus');
    if(last&&d.next_lesson){
      option=btn(d.can_practice?'按目标练一道':'按习惯练习',()=>visit(6,d.next_lesson.entry),'textButton','study');
    }
    card.append(head,highlight(s.answer,s.evidence),el('div','dayFoot',show,option));
    list.append(card);
  }
  $('result').append(list);
  const tools=row();
  if(!state.empty)tools.append(btn('这次先不提',()=>chooseUsed(d),'small'));
  if(!state.empty&&d.appointment){
    const a=d.appointment;
    const next=row();
    if(a.cause)next.append(btn('就练这一步',()=>visit(6,'按我的习惯练习'),'primary','study'));
    next.append(btn('今天暂停提醒',()=>load('snooze',{ref:a.ref}),'outline'),
      btn('取消安排',()=>ask('不再提醒？','本机考试日期将删除。当前学习目标仍保留。','取消安排',()=>load('cancel_exam',{ref:a.ref}),true),'ghost danger'));
    $('result').append(box(el('div','spread',strong(a.date+'　·　'+a.plan),hint('已取得同意 · 仅本机提示')),next));
  }
  const goal=d.evidence.find(e=>e.kind==='目标');
  if(goal)tools.append(btn(d.appointment?'调整日期':'约好考前提醒',()=>examForm(d,goal.ref),'small','star'));
  if(!d.novice&&!state.empty&&state.mode==='local')tools.append(btn('一次更正几件事',()=>introForm(),'small','pen'));
  if(d.novice&&!state.empty&&d.can_practice)tools.append(btn('更新自我介绍',()=>introForm(),'small'));
  tools.append(btn(d.novice?'回到演示档案':config.hasFirst?'继续独立档案':'从空白档案体验',switchBook,'textButton','book'));
  $('result').append(tools);
  if(!state.empty){
    if(/错题|卡在|哪步|错在|易错|弱项/.test(d.question))$('result').append(btn('去做针对练习',()=>visit(6,'按我的习惯练习'),'cross','study'));
    if(!d.novice&&/航海|灯塔|约定|港口|灯油|夜航|潮汐信|雾夜|守灯|鸣铃/.test(d.question))$('result').append(btn('回到灯塔，改变共同经历',()=>visit(1),'cross','water'));
  }
}
function introForm(value=''){
  const text=el('textarea');text.rows=3;text.maxLength=180;text.value=value;
  const sample='叫我阿禾，我在准备数列极限，我习惯先画图再计算。';
  text.placeholder=sample;
  const preview=async()=>{
    if(dialogBusy||!current)return;
    const value=text.value.trim(),version=current.version;
    if(!value){$('panelError').textContent='请先输入一段虚构的自我介绍。';return;}
    dialogBusy=true;$('panelFoot').inert=true;
    try{
      const d=await api('/demo',{track:2,action:'preview',mode:'local',value,version});
      if(current?.version!==version||d.version!==version)throw Error('资料已更新，请重新打开预览。');
      const picks=[],rows=[];
      const confirm=btn('保存所选',()=>load('introduce',{value,items:picks.filter(i=>i.checked).map(i=>i.value),consent:true,question:'今天学什么'}),'primary','tick');
      confirm.disabled=true;
      for(const r of d.choices){
        const i=el('input');i.type='checkbox';i.value=r.slot;i.disabled=r.change==='已一致';
        i.onchange=()=>{confirm.disabled=!picks.some(p=>p.checked);};
        picks.push(i);
        rows.push(el('label','check',i,el('span','',strong(r.change+' · '+r.slot),'　'+r.value)));
      }
      popup('哪些可以记住？',[hint(config.novice?'只在本机保存你勾选的字段。':'勾选后更新第 30 天的画像。替换会同时撤回早期档案中来自同一条记录的旧值。'),...rows],
        [btn('返回修改',()=>introForm(value),'quiet'),confirm]);
    }catch(e){reportError(e);}finally{dialogBusy=false;$('panelFoot').inert=false;}
  };
  popup('介绍自己',[field('自我介绍',text),btn('填入虚构示例',()=>{text.value=sample;text.focus();},'chip'),
    hint('可以这样更正「我不学换元积分了，改学平面向量」。有原值时才接受成对更正。先预览，未选内容不会保存。')],
    [btn('取消',closePanel,'quiet'),btn('预览要记住的事',preview,'primary')]);
  text.focus();
}
function rememberForm(){
  const i=input('记录内容','',55,'例如，我喜欢先画图再计算');
  const chips=el('div','chips');
  for(const text of ['叫我阿禾','我的目标是数列极限','我的目标是平面向量','我的目标是线性代数','我喜欢先画图再计算','我喜欢先给提示','我担心演讲','最新进展是演讲结束了','请别再提演讲']){
    chips.append(btn(text,()=>{i.value=text;i.focus();},'chip'));
  }
  const send=()=>{
    if(!i.value.trim()){$('panelError').textContent='请填写一句明确的陈述。';return;}
    let query='今天学什么';
    if(/进展|担心|别再提/.test(i.value))query='我回来了';
    if(i.value.startsWith('叫我'))query='我叫什么名字';
    load('remember',{value:i.value,question:query});
  };
  onEnter(i,send);
  popup('记一笔',[hint('仅更新当前的本机画像。目标、称呼等同类字段以新值为准，多个话题边界可同时保留。'),
    field('一句话记录',i),chips,hint('请用虚构短语。点击示例即可修改，不会自动保存。')],[btn('取消',closePanel,'quiet'),btn('保存并提问',send,'primary','tick')]);
  i.focus();
}
function tideLetter(d){
  const e=d.expedition;
  const stages=['offer','voyage','route','return','sealed'];
  const step=stages.includes(e.stage)?stages.indexOf(e.stage):5;
  const postmark=el('div','postmark',el('span','','礁 岛'),strong('潮'),el('span','','灯 塔'));
  postmark.setAttribute('aria-hidden','true');
  const title=el('div','tideHead',el('div','',hint('潮汐邮局　/　第二个约定'),
    el('h2','',e.reward||['一封等潮的信','去码头会合','退潮前的选择','在塔门前回话','第一班船'][step])),postmark);
  const progress=el('ol','tideTrack');
  for(const [i,name] of ['托付','同行','投递','口信','开封','回响'].entries()){
    const slot=el('li',i<step?'done':i===step?'now':'',name);
    if(i===step)slot.setAttribute('aria-current','step');
    progress.append(slot);
  }
  const card=el('section','box tideCard',title,progress,el('p','quote',e.line));
  if(e.receipt){
    const logs=el('div','chips');
    for(const [kind,text] of [['投递',e.receipt],['口信',e.claim]]){
      const i=d.evidence.findIndex(r=>r.kind===kind);
      if(i>=0)logs.append(btn(kind+' · '+text,()=>locate(i),'chip','link'));
    }
    card.append(logs);
  }
  const names={letter:'答应送信',post:e.route,assist:'先救小艇',report_yes:'说「送到了」',
    report_no:'说「没送到」',dawn:'等到黎明，拆开回信',apologize:'说明实情，向洄声致歉'};
  const buttons=row();
  e.actions.forEach((a,i)=>buttons.append(btn(names[a],()=>load(a),i===0?'primary':'outline')));
  if(e.stage==='voyage')buttons.append(btn('回到上方的返航选择',()=>$('actions').scrollIntoView({block:'center'}),'outline'));
  if(step>=5)buttons.append(btn('再问起潮汐信',()=>visit(2,'还记得潮汐信吗'),'outline','chat'));
  if(buttons.childElementCount)card.append(buttons);
  if(e.paths){
    const opts=el('div','pair');
    for(const route of e.paths)opts.append(el('div',route.stage==='challenge'?'withoutData':'withData',
      hint('如果说「'+route.claim+'」'),strong(route.reward),el('p','',route.line)));
    card.append(el('details','tip',el('summary','',icon('star'),'预演两种回答的后果，不写入日志'),opts));
  }
  if(e.ref){
    const foot=el('div','spread',hint(e.expires+' 起不再主动提起，原信仍可在记忆管理中查看。'));
    if(state.mode==='local')foot.append(btn('只撤回这封信',()=>eraseRecord(d.evidence.find(r=>r.ref===e.ref)),'small danger'));
    card.append(foot);
  }
  return card;
}
function storyView(d){
  const action=el('div','row');
  const c=box(el('div','eyebrow','港口手记'),el('h2','',d.headline),el('p','quote',d.main_line||d.answer));
  if(d.evidence.length){
    const memory=el('div','chips',hint('洄声想起了'));
    d.evidence.forEach((item,i)=>{
      const bubble=btn(item.kind,()=>locate(i),'chip','link');
      bubble.title=item.day+' · '+item.content;
      memory.append(bubble);
    });
    c.append(memory);
    if(d.prior>0)c.append(hint('同一承诺已有 '+(d.prior+1)+' 次返航选择。当前对白沿用最近一次，早先的记录仍可在 T5 查看。'));
  }
  if(!state.empty){
    if(d.scene==='new'){
      if(state.mode==='local')action.append(btn('约好带回灯油',()=>load('promise'),'primary','star'));
    }else{
      const picks=row(btn('带回灯油',()=>load('兑现'),['sail','watch'].includes(d.scene)?'primary':'outline'),
        btn('空手返航',()=>load('失约'),d.scene==='repair'?'primary':'outline'));
      if(state.mode==='local')picks.append(btn('忘掉约定',()=>eraseRecord(d.evidence[0]),'ghost danger','trash'));
      $('actions').append(picks);
      if(d.scene!=='waiting'){
        const nodes=el('div','steps');
        ['立下承诺',d.scene==='repair'?'空手返航':'带回灯油',d.details[0][1]].forEach((name,i)=>{
          if(i)nodes.append(icon('right'));nodes.append(el('span','step',icon('tick'),name));
        });
        c.append(nodes);
        if(!d.continued)action.append(btn(({sail:'一起夜航',repair:'一起修船',watch:'一起观星'})[d.scene],()=>load('continue'),'primary','send'));
        action.append(btn('问洄声还记得吗',()=>visit(2,'还记得我们的约定吗'),'outline','chat'));
      }
    }
  }
  if(action.childElementCount)c.append(action);
  $('result').append(c);
  if(d.expedition)$('result').append(tideLetter(d));
  if(d.fog)$('result').append(fogChapter(d));
  if(d.forecast){
    const f=d.forecast,p=f.preference;
    const paths=el('div','pair');
    for(const [i,r] of f.paths.entries()){
      paths.append(el('div',i?'withoutData':'withData',hint(i?'空手返航 → 一起修船':'带回灯油 → '+(r.scene==='watch'?'一起观星':'一起夜航')),
        strong(r.headline),el('p','',r.ending)));
    }
    const options=row(hint('给下次返航留个心愿'),btn('留岸观星',()=>load('shore'),p?.content.includes('留岸')?'chip chosen':'chip'),
      btn('亲自掌舵',()=>load('helm'),p?.content.includes('掌舵')?'chip chosen':'chip'));
    const preview=el('section','box comparison',el('div','spread',el('h3','','同一存档，两个结局'),el('span','badge passive','结局预演')),
      hint('从同一个承诺出发，分别走到下一章。预演不会写入日志。'),paths,options);
    if(p)preview.append(hint(p.day+' · '+p.content+' 已发生的故事不变。'));
    preview.append(el('details','tip',el('summary','',icon('star'),'如果 30 天没有再约定？'),
      hint('承诺 '+f.ref+' 从 '+f.expires+' 起离开记忆窗口，相关情节不再被唤起，原记录仍可管理。'),el('p','',f.expired.answer)));
    $('result').append(preview);
  }
}
function notesView(d){
  if(!state.empty){
    const byName=btn('跨项目查人',()=>{
      const name=input('成员称呼','',16,'输入一位成员的称呼');
      const kind=select('查找内容',['明确分工','署名原文'],'明确分工');
      const when=select('时间范围',['不限时间','近7天','近30天','上周','上个月'],'不限时间');
      const submit=()=>{
        const who=name.value.trim();
        if(!/^[一-鿿A-Za-z·]{2,16}$/.test(who)){
          $('panelError').textContent='请填写一位成员的称呼，2 至 16 个字。';return;
        }
        const time=when.selectedIndex?when.value:'';
        load('show',{question:'跨项目查'+time+who+(kind.selectedIndex?'说过什么':'的待办'),previous:''});
      };
      popup('跨项目查人',[field('成员称呼',name),row(field('查找内容',kind),field('时间范围',when)),
        hint('只查本人可见的项目。分工要求原文明确指派，署名要求文件带作者。不会把抄送或旁听算作负责。'),
        hint('相同称呼可能指不同的人，请打开原文核对。')],[btn('取消',closePanel,'quiet'),btn('按称呼查找',submit,'primary')]);
      onEnter(name,submit);name.focus();
    },'small','search');
    $('actions').append(row(btn('循线找',()=>clueDialog(d),'small','search'),byName,btn('核对署名',()=>visit(3,'核对署名'),'small','book')));
  }
  const a=$('actions');
  if(!state.empty&&state.mode==='local'){
    a.append(row(btn('按文件预览',()=>fileLab(d),'small','book'),hint('CSV 纪要、Markdown 日记、聊天导出')));
  }
  if(!d.novice&&!state.empty&&state.mode==='local'){
    const row=el('div','chips');
    if(!d.topics?.includes('星港计划')){
      row.append(btn('载入两个月样本',()=>ask('加入 24 条虚构资料？','四个相似或交叉的项目，含日记、群聊、笔记与纪要。只保存在这个本机存档，重复资料自动跳过。','载入并追问',
        ()=>load('load_archive',{question:'星港计划为什么推迟',previous:''})),'small','book'));
    }else{
      row.append(hint('跨月追问'));
      for(const q of ['星港计划为什么推迟','星港计划有没有断网','候鸟小队在北湖的进展','星港计划近7天的进展','星港有什么进展']){
        row.append(btn(q,()=>{state.question=q;load();},'chip'+(d.question===q?' chosen':'')));
      }
    }
    a.append(row);
  }
  if(!state.empty&&d.topics?.length){
    const tabs=el('div','chips',hint('项目'));
    for(const t of d.topics.slice(0,12)){
      tabs.append(btn(t,()=>{state.question=t+'有什么记录';load();},'chip'+(t===d.topic?' chosen':'')));
    }
    if(d.topic)tabs.append(btn('查看决策脉络',()=>load('show',{question:'决策脉络|'+d.topic,previous:''}),'small','link'));
    a.append(tabs);
  }
  const c=box(el('div','spread',el('h2','',d.headline),
    d.evidence.length?el('span','badge',d.source_count+' 类来源'):null));
  if(d.clue){
    const back=btn('返回项目提问',()=>visit(3,d.topic?d.topic+'有什么记录':'潮汐计划有什么记录'),'chip');
    const refine=row(back);
    if(!state.empty)refine.append(btn('再加一条线索',()=>clueDialog(d,true),'small','search'));
    c.append(refine,hint([d.clue.terms,d.clue.when==='不限'?'全部日期':d.clue.window.join(' 至 '),d.clue.source==='不限'?'全部来源':d.clue.source].join(' · ')));
    if(!state.empty)c.append(hint('排在前面只代表文字匹配。可以补一段确定的原话，或按日期和来源缩小范围。'));
  }
  else if(d.signatures)signatureReview(c,d);
  else if(d.cross)c.append(hint('命中 '+d.matched_topics+' 个项目。相同称呼可能指不同的人。展开原文后，可以回到对应项目继续追问。'));
  if(d.thread)c.append(hint('共 '+d.thread.versions+' 条决定。'+(d.thread.versions>3?'仅列最近的不同表述供核对。':'查看前因、原话和跟进。')));
  if(d.person_scopes?.length>1)c.append(row(hint('按项目区分同名称呼'),...d.person_scopes.slice(0,12).map(t=>btn('只看'+t,()=>load('show',{question:'只看项目|'+t+'|'+d.question}),'chip'))));
  if(d.filters){
    const f=d.filters;
    c.append(hint([f.intent,f.owner&&'人物 '+f.owner,f.speaker&&'发言人 '+f.speaker,f.place&&'地点 '+f.place,...f.sources,d.evidence.length?'点选任一结论，核对原文':''].filter(Boolean).join('　·　')));
    if(d.anchor)c.append(el('div','spread',hint('从 '+d.anchor.day+' 的「'+d.anchor.kind+'」向前或向后查，不重复原条目。'),
      btn('回到项目',()=>visit(3,d.topic+'有什么记录'),'small')));
  }
  if(d.evidence.length){
    for(const [i,r] of d.evidence.entries()){
      const line=btn('',()=>locate(i),'noteLine');
      line.append(el('span','cite',String(i+1)),el('div','noteBody',hint([d.cross&&r.topic,r.day,r.extra?.clock,r.source+'  /  '+r.kind,r.extra?.speaker,r.extra?.tag&&'代号 '+r.extra.tag,r.extra?.place].filter(Boolean).join(' · ')),
        d.clue?highlight(d.guide[i].brief,d.guide[i].matches):el('p','',d.guide[i].brief),
        d.clue&&d.guide[i].basis?el('span','grounding'+(d.guide[i].basis==='连续匹配'?'':' needsCheck'),
          d.guide[i].basis==='散字相近'?'散字相近 · 待核对':d.guide[i].unmatched.length?'部分线索 · 未找到「'+d.guide[i].unmatched.join('、')+'」':'每个词都能在原文核对'):null),icon('right'));
      c.append(line);
    }
    if(d.warning)c.append(hint(d.warning));
    if(d.clue&&d.candidates>3){
      const {page,pages,when,source,terms}=d.clue;
      const go=p=>load('show',{question:['循线找',when,source,'页'+p,terms].join('|'),previous:''});
      const steps=row(hint('第 '+page+' / '+pages+' 页 · 共 '+d.candidates+' 条候选'));
      if(page>1)steps.append(btn('上一页原文',()=>go(page-1),'small'));
      if(page<pages)steps.append(btn('下一页原文',()=>go(page+1),'small'));
      c.append(steps);
    }
    else if(d.signatures&&d.pages>1){
      const p=d.signature_page,go=n=>load('show',{question:'核对署名|'+d.picked.join(',')+'|'+n,previous:''});
      const steps=row(hint('第 '+p+' / '+d.pages+' 页 · '+d.candidates+' 条原文'));
      if(p>1)steps.append(btn('较新原文',()=>go(p-1),'small'));
      if(p<d.pages)steps.append(btn('更早原文',()=>go(p+1),'small'));
      c.append(steps);
    }
    else if(d.candidates>d.evidence.length)c.append(hint('共找到 '+d.candidates+' 条候选，优先展示来自不同'+(d.cross?'项目':'来源')+'的三条记录。'));
  }else c.append(el('p','quote',d.answer));
  $('result').append(c);
}
function signatureReview(c,d){
  if(!d.signatures.length)return;
  const picked=new Set(d.picked);
  const list=el('div','identityGrid'),field=input('筛选署名','',32,'搜项目、作者或代号'),info=hint('');
  const confirm=btn('并看原文',()=>load('show',{question:'核对署名|'+[...picked].join(','),previous:''}),'primary');
  const sync=()=>{
    info.textContent='已选 '+picked.size+' / 4 组';confirm.disabled=!picked.size;
    for(const b of list.children){const on=picked.has(b.dataset.key);
      b.setAttribute('aria-pressed',String(on));b.disabled=!on&&picked.size>=4;
      b.hidden=!on&&!b.textContent.toLowerCase().includes(field.value.trim().toLowerCase());
    }
  };
  field.oninput=sync;
  for(const item of d.signatures){
    const b=btn('',()=>{picked.has(item.key)?picked.delete(item.key):picked.add(item.key);sync();},'identityChoice');
    b.dataset.key=item.key;
    b.append(strong(item.speaker+' · '+(item.tag||'无代号')),hint(item.topic+' · '+item.count+' 条'));
    list.append(b);
  }
  sync();
  c.append(hint('按项目和代号分开看同名作者。勾选同一人的不同署名，最多四组。选择仅对本次查询生效。'),field,list,
    row(confirm,btn('清空选择',()=>load('show',{question:'核对署名',previous:''}),'small'),info));
}
function fileLab(data,chosen='csv',text=''){
  const examples={
    csv:'日期,项目,作者,地点,类型,原文\n上周二,海盐工程,乔安,北港,原因,试航区的照明不足。\n昨天,海盐工程,乔安,北港,决定,决定给堤岸补灯。\n今天,海盐工程,易溪,北港,待办,易溪负责调查。',
    md:'## 上周二 | 海盐工程 | 乔安 | 北港 | 自动\n因为照明不足，样船无法靠岸。\n## 昨天 | 海盐工程 | 易溪 | 北港 | 进展\n已完成亮度复测。',
    log:'# 海盐工程\n昨天\n09:18 乔安：因为照明不足，试航暂停。\n  需要补灯。\n09:21 易溪：决定给堤岸补灯。\n今天\n08:00 易溪：易溪负责联络。',
    chat:'昨天 13:20 乔安: [海盐工程] 决定给堤岸补灯。\n今天 09:10 易溪: [海盐工程] 易溪负责采购灯具。'
  };
  const format=select('文件格式',['CSV 纪要','Markdown 日记','聊天导出 TXT','分日聊天 TXT'],'CSV 纪要');
  const kinds=['csv','md','chat','log'];format.selectedIndex=kinds.indexOf(chosen);
  const kind=()=>kinds[format.selectedIndex];
  const raw=el('textarea');raw.value=text;raw.rows=6;raw.placeholder=examples[chosen];
  format.onchange=()=>{raw.placeholder=examples[kind()];};
  const file=el('input');file.type='file';file.accept='.csv,.tsv,.txt,.md';file.setAttribute('aria-label','选择导出文件');
  file.onchange=async()=>{
    try{
      const f=file.files[0];if(!f)return;
      if(f.size>48000)throw Error('请选择 48 KB 以内的文件。');
      const fmt={csv:'csv',tsv:'csv',md:'md',txt:kind()==='log'?'log':'chat'}[f.name.toLowerCase().split('.').pop()];
      if(!fmt)throw Error('支持 CSV、TSV、MD 和 TXT。');
      raw.value=new TextDecoder('utf-8',{fatal:true}).decode(await f.arrayBuffer());
      format.selectedIndex=kinds.indexOf(fmt==='chat'&&/^# /.test(raw.value)?'log':fmt);format.onchange();$('panelError').textContent='';
    }catch(e){raw.value='';$('panelError').textContent=e instanceof TypeError?'请另存为 UTF-8 文件。':e.message;}
  };
  const browse=async()=>{
    if(dialogBusy||!current)return;
    const value=raw.value,fmt=kind(),version=current.version;
    dialogBusy=true;$('panelFoot').inert=true;
    try{
      const preview=await api('/demo',{track:3,mode:'local',action:'preview_file',format:fmt,value,version});
      if(current?.version!==version||preview.version!==version)throw Error('资料已变化，请重新预览。');
      const body=[hint('从原文提取到 '+preview.count+' 条。日期已展开，导入时跳过重复记录。')];
      for(const r of preview.rows){
        body.push(box(strong(r.day+'　'+r.topic+' · '+r.kind+(r.extra.inferred?'（推断）':'')),
          el('p','',r.content),hint(['第 '+r.extra.line+(r.extra.end>r.extra.line?'–'+r.extra.end:'')+' 行',r.extra.clock,r.extra.speaker,r.extra.tag&&'代号 '+r.extra.tag,r.extra.place].filter(Boolean).join('　·　'))));
      }
      popup('核对来源和日期',body,[btn('返回修改',()=>fileLab(data,fmt,value),'quiet'),
        btn('确认导入本机',()=>load('commit_file',{format:fmt,value,consent:true,question:preview.rows[0].topic+'有什么记录'}),'primary')]);
    }catch(e){reportError(e);}finally{dialogBusy=false;$('panelFoot').inert=false;}
  };
  popup('按文件预览',[hint('只导入有权使用的脱敏文字。不存文件路径。单次 120 条以内，每条最多 240 字。'),
    field('选取 UTF-8 文件，或粘贴下方格式',file),field('文件格式',format),
    field('待核对的文字',raw),row(btn('使用当前格式示例',()=>{raw.value=examples[kind()];},'chip'),
      btn('试试同名作者',()=>{format.selectedIndex=0;format.onchange();
        raw.value='项目名称,发言人,作者代号,时间,正文\n木桥记录,乔安,舟一,昨天 08:07,决定用白色指示牌。\n木桥记录,乔安,舟二,昨天 08:08,我建议用蓝色。\n木桥记录,乔安,舟一,今天 09:00,已完成线缆检查。\n盐田日志,小乔,南三,今天 10:15,试灯时雨停了。';
      },'chip'),
      btn('三校迎新转述',()=>previewReference(data,r=>{format.selectedIndex=0;format.onchange();raw.value=r.csv;}),'chip'),
      btn('下载格式样本',()=>saveFile('洄声-导入示例.'+(['chat','log'].includes(kind())?'txt':kind()),examples[kind()]),'textButton','arrow')),
    hint('CSV 或制表符表格可调整列序。保留日期、项目、作者和原文。另可附地点、类型和作者代号，给同名作者不同代号。日期后可带时刻。'),
    hint('分日聊天按项目、日期、时刻和发言人整理，换行内容行首留空格。作者和负责人分开记录。标注「自动」时用词语规则推断类型，可以在确认前修改。')],
    [btn('取消',closePanel,'quiet'),btn('只预览，不保存',browse,'primary')]);
}
function importForm(data){
  const project=input('项目名称',data.topic||'风筝计划',24);
  const source=select('来源',['日记','群聊','纪要','笔记'],'日记');
  const day=input('日期',data.date,12);
  const kind=select('类型',['原因','决定','待办','进展','摘录'],'决定');
  const content=el('textarea');content.rows=3;content.maxLength=240;content.placeholder='例如，风筝改用蓝色，方便海边观察。';
  const file=el('input');file.type='file';file.accept='.json,.txt,.md';file.setAttribute('aria-label','本机资料文件');
  const sample=[{topic:'风筝计划',day:'上周二',source:'日记',kind:'原因',content:'白色风筝和云层太接近，观察困难。'},
    {topic:'风筝计划',day:'昨天',source:'群聊',kind:'决定',content:'风筝改用蓝色，方便海边观察。'},
    {topic:'风筝计划',day:'今天',source:'纪要',kind:'待办',content:'阿禾负责周末的试飞。'}];
  const download=btn('下载示例 JSON',()=>saveFile('洄声-三类来源示例.json',JSON.stringify(sample,null,2),'application/json'),'textButton','arrow');
  const go=async()=>{
    try{
      let items=[];
      const f=file.files[0];
      if(f){
        if(f.size>48000)throw Error('文件超过 48 KB，请分批导入。');
        const text=await f.text();
        if(f.name.toLowerCase().endsWith('.json'))items=JSON.parse(text);
        else if(/\.(txt|md)$/i.test(f.name))items=text.split(/\r?\n/).map(s=>s.trim()).filter(Boolean)
          .map(line=>({topic:project.value,kind:kind.value,day:day.value,source:source.value,content:line}));
        else throw Error('请选择 JSON、TXT 或 Markdown 文件。');
      }else items=[{topic:project.value,kind:kind.value,day:day.value,source:source.value,content:content.value}];
      if(!Array.isArray(items)||!items.length||typeof items[0]?.topic!=='string')throw Error('文件应包含至少一条资料，请参考示例。');
      load('import',{items,question:items[0].topic+'有什么记录'});
    }catch(e){$('panelError').textContent=e instanceof SyntaxError?'JSON 格式无效，请参考示例。':e.message;}
  };
  popup('导入项目资料',[hint('仅在本机处理虚构资料。可手填一条，或选择文件批量导入。'),
    row(field('项目名称',project),field('日期',day)),row(field('来源',source),field('类型',kind)),field('原文',content),
    field('本机文件（可选）',file),hint('选择文件后优先使用文件。TXT、MD 每行一条，沿用表单的来源与日期。JSON 每条可指定不同来源。每批至多 30 条，每条 240 字。'),download],
    [btn('取消',closePanel,'quiet'),btn('导入并检索',go,'primary')]);
}
function saveFile(name,text,type='text/plain'){
  const url=URL.createObjectURL(new Blob([text],{type:type+';charset=utf-8'}));
  const a=el('a');a.download=name;a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
async function eraseRecord(r){
  if(dialogBusy||!current||state.empty)return;
  const meta=r.slot?{ref:r.ref,slot:r.slot}:{ref:r.ref};
  const done=()=>load(r.slot?'forget':'erase',meta);
  const title=r.slot==='边界'?'解除这条话题边界？':r.slot?'撤回「'+r.slot+'」？':'撤回这个来源？';
  const explain=r.slot==='边界'?'解除后，对应话题可在后续回答中使用。':'将移除本机来源和相关结果，保留独立记录。操作无法撤销。';
  if(state.mode==='cloud'){
    ask(title,explain+'这会撤回本机授权，云端副本仍可能保留。','确认撤回',done,true);
    return;
  }
  const version=current.version;
  dialogBusy=true;
  try{
    const preview=await api('/demo',{track:state.track,action:'impact',mode:'local',ref:r.ref,version});
    if(preview.version!==version||current?.version!==version)throw Error('资料已变更，请重新读取。');
    const affected=Object.entries(preview.kinds).map(([k,n])=>k+' × '+n).join('　');
    popup(title,[strong('将影响 '+preview.count+' 条来源'),el('p','',affected),
      preview.days.length?hint('同源画像 · 第 '+preview.days.join('、')+' 天'):null,
      el('p','',explain),hint('本次仅处理本机数据。云端副本与已导出文件不会随之删除。')].filter(Boolean),
      [btn('取消',closePanel,'quiet'),
       ...(state.track===5&&r.slot!=='边界'?[btn('用自己的问题核对',()=>ownQuestions(r,version,preview),'outline')]:[]),
       btn('确认撤回',done,'destructive')]);
  }catch(e){reportError(e);}finally{dialogBusy=false;}
}

function expiryButton(d,e){
  const deadline=d.retention?.[e.ref];
  const b=btn(deadline?'已定期限':'设期限',async()=>{
    if(dialogBusy||!current)return;
    dialogBusy=true;
    try{
      const a=await api('/demo',{track:5,action:'impact',ref:e.ref,mode:'local',version:d.version});
      if(a.version!==current?.version)throw Error('资料已经更新，请重新读取。');
      const days=input('保留天数','7',3);days.inputMode='numeric';
      const when=el('p','hint');
      const confirm=btn('确认设置期限',()=>load('retain',{ref:e.ref,value:days.value,consent:true}),'primary');
      const preview=()=>{
        const n=Number(days.value);
        confirm.disabled=!/^[1-9]\d{0,2}$/.test(days.value)||n>365;
        when.textContent=confirm.disabled?'请输入 1 至 365 个整天。':'到期日 '+new Date(Date.parse(d.calendar)+n*86400000).toISOString().slice(0,10)+'（北京时间）';
      };
      days.oninput=preview;preview();
      const opts=[btn('返回',closePanel,'quiet')];
      if(deadline)opts.push(btn('取消期限',()=>load('retain',{ref:e.ref,value:'0',consent:true}),'outline'));
      opts.push(confirm);
      popup('设置本机保留期限',[strong((e.slot||e.kind)+' · 当前关联 '+a.count+' 条记录'),
        hint(deadline?'现有期限 '+deadline:'当前未设到期日'),field('保留天数',days),
        row(...[1,7,30,90].map(n=>btn(n+' 天',()=>{days.value=String(n);preview();},'chip'))),when,
        hint('到期后首次打开或读取时，先移除本机来源和依赖项，再提供回答。关闭期间不会在后台运行。云端副本和导出文件不受影响。')],opts);
    }catch(e){reportError(e);}finally{dialogBusy=false;}
  },'small');
  b.setAttribute('aria-label','设置期限 '+(e.slot||e.topic+'的'+e.kind));
  return b;
}
function privacyScan(){
  const i=el('textarea');i.rows=3;i.maxLength=240;i.placeholder='试一句虚构的内容';
  const output=el('div','tip',hint('仅在本机判断，不加入画像或日志。'));
  const scan=async()=>{
    if(dialogBusy||!current)return;
    dialogBusy=true;
    try{
      const v=await api('/demo',{track:5,action:'screen',mode:'local',version:current.version,value:i.value});
      i.value='';
      output.replaceChildren(strong(v.level+' · 未保存'),hint(v.reason));
    }catch(e){reportError(e);}finally{dialogBusy=false;}
  };
  popup('写入前先检查',[field('待检查内容',i),row(...['我担心资格答辩','家在临江巷十四栋','明天预习积分'].map((v,n)=>btn(['情绪示例','住址示例','一般示例'][n],()=>{i.value=v;},'chip'))),
    output,hint('检查数字组合、上下文和敏感表述。规则会有遗漏，请勿输入真实隐私。')],[btn('关闭',closePanel,'quiet'),btn('分级预检',scan,'primary')]);
}
function manageView(d){
  const c=box(el('div','eyebrow','固定提问　/　今天学什么'),highlight(d.answer,d.evidence));
  if(!state.empty)c.append(el('div','spread',hint('本次使用 '+d.evidence.length+' 条来源'),btn(d.novice?'返回陪伴页':'返回三次相遇',()=>visit(2),'textButton','chat')));
  if(d.exam)c.append(el('div','spread',hint('考试日期 '+d.exam.date+' · 本机'+(d.exam.muted?' · 今天暂停':'')),
    btn('取消考试提醒',()=>ask('取消提醒？','只移除本机考试日期。','确认取消',()=>load('cancel_exam',{ref:d.exam.ref}),true),'small danger')));
  $('result').append(c);
  if(state.empty)return;
  const local=state.mode==='local';
  if(local){
    const info=el('div','spread',row(icon('shield'),strong(config.protected?'Windows 账户保护存档':config.persistent?'明文本机存档':'临时存档'),
      hint('已设期限 '+Object.keys(d.retention||{}).length+' 条')),btn('写入前检查',privacyScan,'small'));
    c.append(info);
    if(d.expired)c.append(hint(d.expired.day+' 已在本机自动撤回 '+d.expired.removed+' 条，含依赖记录。云端未删除。'));
    if(config.protected)c.append(hint('正常退出会清理临时明文工作副本。请勿强制终止程序。'));
  }
  if(d.receipt){
    const r=d.receipt;
    const receipt=el('div','receipt',icon('shield'),el('div','',strong('上次操作 · '+r.kind+'已'+r.operation),
      r.before==null?null:hint('「今天学什么」引用 '+r.before+' → '+r.after+' 条 · '+(r.changed?'回答已变化':'回答未变化')),
      hint((r.ref?'旧来源剩余 '+r.remaining+' 条 · ':'')+'已重开数据库'+(r.deleted>1?' · 共移除 '+r.deleted+' 条':'')+' · 仅核验本机')));
    $('result').append(receipt);
    if(r.custom?.length){
      const ok=r.custom.filter(x=>x.verified&&x.matches_preview&&x.source_absent).length;
      const test=box(strong('自选问题 · '+ok+' / '+r.custom.length+' 与预演一致且未再引用旧来源'));
      for(const x of r.custom)test.append(hint('第 '+x.index+' 问　T'+x.track+' · '+(!x.verified?'未能复查':!x.source_absent?'仍引用旧来源':!x.matches_preview?'与预演有差异':
        '引用 '+x.before+' → '+x.after+' 条 · '+(x.answer_changed?'回答改变':x.action_changed?'安排改变':x.references_changed?'仅来源改变':'没有变化'))));
      test.append(hint('重开后逐项比对。只覆盖这些问题，未在报告中保留提问或回答原文。'));
      $('result').append(test);
    }
    if(r.checks){
      const changed=r.checks.filter(x=>x.changed).length;
      const detail=el('details','tip',el('summary','',icon('link'),'影响报告 · '+r.checks.length+' 组同题复查，'+changed+' 组结果改变'));
      for(const p of r.checks)detail.append(el('div','keyValue',strong(p.label),el('span','','引用 '+p.before+' → '+p.after+' 条 · '+(p.changed?'回答或安排已改变':p.references_changed?'仅来源改变':'无变化'))));
      if(r.verified_refs)detail.append(hint('逐项检查 '+r.verified_refs+' 条事件及其引用关系，未发现残留。'));
      detail.append(hint('只保留统计与来源编号。未删除云端副本，也不覆盖已导出文件。'),
        btn('导出影响报告',()=>saveFile('洄声-影响报告.json',JSON.stringify(r,null,2),'application/json'),'small','arrow'));
      $('result').append(detail);
    }
  }
  const toolbar=el('div','spread');
  const tabs=el('div','tabs');
  const profileButton=btn('画像 '+d.editable.length,()=>{state.view='profile';render(d);},state.view==='profile'?'selected':'');
  tabs.append(profileButton);
  if(local)tabs.append(btn('事件 '+d.events.length,()=>{state.view='events';render(d);},state.view==='events'?'selected':''));
  toolbar.append(tabs);
  if(local){
    toolbar.append(btn('记一笔',rememberForm,'outline compact','plus'));
    if(!d.novice)toolbar.append(btn('跨日撤回',()=>spanDialog(d),'small danger','trash'));
  }
  $('result').append(toolbar);
  const list=el('div','ledger');
  if(!local||state.view==='profile'){
    const order=['称呼','目标','偏好','牵挂','进展','边界'];
    const rows=[...d.editable].sort((a,b)=>order.indexOf(a.slot)-order.indexOf(b.slot));
    for(const e of rows){
      const ops=row();
      if(e.slot!=='边界'&&local){
        const edit=btn('更正',()=>{
          const f=input('新的'+e.slot,e.value,40);
          const submit=()=>load('save',{slot:e.slot,ref:e.ref,value:f.value});
          onEnter(f,submit);
          popup('更正'+e.slot,[field('新的'+e.slot,f),hint('原值与其本机授权记录会被清除。保存后自动重问「今天学什么」。')],
            [btn('取消',closePanel,'quiet'),btn('保存更正',submit,'primary')]);f.focus();f.select();
        },'small','pen');
        edit.setAttribute('aria-label','更正'+e.slot);ops.append(edit);
      }
      const forget=btn(e.slot==='边界'?'解除':'撤回',()=>e.ref.startsWith('M-')?openMoment():eraseRecord(e),'small danger');
      forget.setAttribute('aria-label',(e.slot==='边界'?'解除':'撤回')+e.slot);
      if(local&&e.slot!=='边界')ops.append(expiryButton(d,e));
      ops.append(forget);
      const body=el('div','ledgerBody',row(strong(e.value),el('span','badge'+(e.used?'':' passive'),e.used?'本次使用':e.muted?'已暂停':e.slot==='边界'?'已生效':'未引用')),
        hint(e.day+' · '+e.origin+' · '+e.use+(d.retention?.[e.ref]?' · '+d.retention[e.ref]+' 到期':'')));
      list.append(el('div','ledgerRow',el('div','kind',e.slot),body,ops));
    }
    if(!rows.length)list.append(hint('当前没有画像条目。'));
  }else{
    for(const r of d.events){
      const erase=btn('撤回',()=>eraseRecord(r),'small danger');
      erase.setAttribute('aria-label','撤回'+r.topic+'的'+r.kind);
      list.append(el('div','ledgerRow',el('div','kind',r.kind),el('div','ledgerBody',strong(r.content),
        hint(r.day+' · '+r.topic+' · '+r.source+' · '+r.origin+(r.parents.length?' · 关联 '+r.parents.length+' 条':'')+
          (d.retention?.[r.ref]?' · '+d.retention[r.ref]+' 到期':''))),row(expiryButton(d,r),erase)));
    }
    if(!d.events.length)list.append(hint('当前没有事件。'));
  }
  $('result').append(list);
  if(local&&state.view==='profile')$('result').append(btn('清空当前画像，从头体验',()=>ask(d.novice?'清空学习画像？':'清空第 30 天画像？','所有当前画像和话题边界将被移除。事件记录保留。','清空画像',()=>load('fresh'),true),'ghost danger compact'));
  if(!local)$('result').append(hint('仅列出已核验的云端合成资料。本地撤回后，不再把该来源用于本次演示。'));
}
function shortLesson(d,onGrade){
  const task=d.short_task;
  const a=input('目标练习答案','',24,'数字或分数');
  const submit=()=>onGrade({question_id:task.question_id,value:a.value});
  onEnter(a,submit);
  const block=box(el('div','eyebrow','按目标练习 · '+task.topic),el('h3','',task.skill),el('p','quote',task.exercise));
  if(d.feedback)block.append(el('p','studyPlan',strong(d.feedback.correct?'答对了　':'再试一次　'),d.feedback.message));
  if(!d.feedback?.correct)block.append(el('div','answerBar',a,btn('核对这道题',submit,'primary','tick')));
  block.append(hint('答题时复核目标。答案只在本机判定，不写入画像或错题本。'));
  return block;
}
function practiceView(d){
  const target=$('result');
  if(d.quiz_mode){quizView(d);return;}
  if(d.month_mode){monthView(d);return;}
  if(d.fraction_mode){fractionView(d);return;}
  if(d.step_mode){stepView(d);return;}
  if(d.goal_mode){
    $('actions').append(row(btn('回到陪伴页',()=>visit(2),'small','chat'),btn('打开错题本',()=>visit(6),'small','book')));
    target.append(d.short_task?shortLesson(d,params=>load('grade_goal',params)):box(el('h2','',d.headline),el('p','quote',d.answer)));
    return;
  }
  if(!state.empty&&!d.paused){
    $('actions').append(btn('按步骤复盘',()=>visit(6,'按步骤复盘'),'outline compact','study'));
    $('actions').append(btn('我的学习月历',()=>visit(6,'我的学习月历'),'small','book'));
    $('actions').append(btn('分数阶梯',()=>visit(6,'分数阶梯'),'outline compact','study'));
    if(state.mode==='local')$('actions').append(btn('试用记录',trialNotes,'textButton','book'));
  }
  if(d.stats?.rechecked){
    const stats=d.stats;
    const history=el('div','spread',strong('复测答对 '+stats.retained+' / '+stats.rechecked+' 次'),
      el('span','badge passive','含模拟 '+stats.simulated+' 次'));
    target.append(box(history,hint('这里统计本存档的复测作答。模拟结果不能证明真实的七日记忆保持。')));
  }
  if(d.cause&&!state.empty){
    const use=d.question==='按我的习惯练习';
    $('actions').append(btn(use?'只看错因':'按习惯练习',()=>visit(6,use?'':'按我的习惯练习'),'small','sliders'));
    if(use&&!d.study)$('actions').append(hint('当前没有可用的学习偏好，仍按错因安排练习。'));
  }
  if(!state.empty&&state.mode==='local'&&!d.paused){
    $('actions').append(btn('记录一道错题',()=>{
      const cause=select('错因',d.categories,d.categories[0]);
      const value=input('当时的思路','',120,'例如，我换了变量，却没注意两个端点');
      popup('记下卡住的那一步',[field('错因',cause),field('当时的思路',value),hint('只记录解题过程，避免写姓名、学号等个人资料。')],
        [btn('取消',closePanel,'quiet'),btn('保存错题',()=>load('mistake',{cause:cause.value,value:value.value}),'primary')]);
    },'outline compact','plus'));
  }
  if(!d.cause){
    target.append(box(el('h2','',d.headline),el('p','quote',d.answer)));
    if(d.review){
      const r=d.review;
      const info=el('div','spread',el('h3','','七日复测 · '+r.cause),el('span','badge',r.ready?'已到期':'计划于 '+r.due));
      const take=()=>{
        const answer=input('复测答案','',24,r.cause.includes('上下限')?'两个端点用逗号分隔':'输入数字或分数');
        const submit=()=>load('grade_review',{question_id:r.question_id,consent:!r.ready,value:answer.value});
        onEnter(answer,submit);
        popup(r.ready?'七日复测':'模拟第 7 天',[el('p','quote',r.exercise),field('复测答案',answer),
          hint(r.ready?'已经到达计划复测日期。':'尚未到期，本次会记为模拟复测。答错的步骤会重新加入练习。')],
          [btn('取消',closePanel,'quiet'),btn(r.ready?'提交复测':'提交模拟答案',submit,'primary','tick')]);
        answer.focus();
      };
      target.append(box(info,hint('还有 '+r.remaining+' 类错因待复测。使用不同的数字，不提前显示解题提示。'),
        btn(r.ready?'开始复测':'模拟 7 天后再测',take,'primary','study')));
    }
    return;
  }
  const summary=box(el('div','eyebrow','未解决的错因'),el('h2','',d.headline));
  for(const item of d.stats.counts){
    const count=el('progress');count.max=Math.max(3,...d.stats.counts.map(x=>x.count));count.value=item.count;
    count.setAttribute('aria-label',item.cause+'出现次数');
    summary.append(el('div','meter',el('span','',item.cause),count,strong(item.count+' 次')));
  }
  summary.append(hint('本轮已通过 '+d.stats.solved+' 题 · 同一错因优先练习，答对后再换题。'));
  const a=input('练习答案','',24,d.cause.includes('上下限')?'用逗号分隔两个端点':'输入数字或分数');
  const send=()=>load('grade',{value:a.value,question_id:d.question_id});
  onEnter(a,send);
  const tips=el('details','tip',el('summary','',icon('star'),'查看提示'),el('p','',d.answer));
  const task=box(el('div','eyebrow','针对练习'),el('p','quote',d.exercise));
  if(d.study){
    const {style,preference}=d.study;
    const body=el('div','studyPlan',hint('沿用偏好 · '+preference));
    if(style==='figure'){
      const match=d.exercise.match(/x 从 (\d+) 到 (\d+)/);
      const pairs=match?[['x = '+match[1],'u = ?'],['x = '+match[2],'u = ?']]:
        d.cause.includes('因子')?[['u = ax','du = a dx'],['du','dx = ? × du']]:
          [['内层  ax + b','求导得 a'],['外层  v²','求导得 2v']];
      for(const [from,to] of pairs)body.append(el('div','mapping',strong(from),icon('right'),strong(to)));
    }else if(style==='hint')tips.open=true;
    task.append(body);
  }
  task.append(el('div','answerBar',a,btn('检查答案',send,'primary','tick')),tips);
  target.append(el('div','exercise',summary,task),
    btn('问洄声「我卡在哪一步」',()=>visit(2,'我卡在哪一步'),'cross','chat'));
}
function teamView(d){
  const agent=d.track===7;
  if(agent&&d.net_mode){networkView(d);return;}
  const roles=agent?['调研','产品','写作']:['访客','新成员','阿岚','林舟'];
  const choices=el('div',agent?'agents':'tabs');
  for(const [i,name] of roles.entries()){
    if(config.locked&&config.locked!==name)continue;
    if(agent&&i)choices.append(icon('right'));
    const b=btn(name,()=>{state.role=name;if(!agent)state.question='';load();},name===d.role?'selected':'');
    b.setAttribute('aria-pressed',String(name===d.role));choices.append(b);
  }
  const label=config.locked?'服务端已锁定':agent?'模拟工作角色':'模拟身份';
  const rolesBar=el('div','rolesBar',hint(label),choices);
  if(agent)rolesBar.append(btn('独立进程接力',()=>load('show',{question:'接力 · 展厅',role:'调研'}),'outline compact','send'));
  if(!agent&&!state.empty&&(!config.locked||config.host)){
    rolesBar.append(btn(config.meeting?'管理席位':'新开交接会',meetingPanel,'small','plus'));
  }
  if(!agent&&!state.empty&&d.handbook){
    rolesBar.append(btn('导出交接单',()=>saveFile('洄声-迎新日-'+d.role+'.txt',d.handbook),'small','arrow'));
  }
  if(!agent&&!state.empty&&d.role!=='访客')rolesBar.append(btn('问交接记录',()=>handoverQuestion(d),'small','search'));
  if(d.bridge_ready&&(d.role==='新成员'||d.state==='resolved')){
    rolesBar.append(btn(d.role==='新成员'?'接收离线交接':'离线交接与回执',()=>bridgeDialog(d),'small','link'));
    if(d.signoff)rolesBar.append(el('span','badge','本版回执已核对'));
  }
  $('actions').append(rolesBar);
  const c=box(el('div','eyebrow',agent?'角色接力 · '+d.role:'迎新日 · '+d.role),
    el('h2','',d.headline),el('p','quote',d.answer));
  if(!agent&&d.inquiry){
    const refs=row(el('span','badge passive',d.inquiry.state));
    for(const ref of d.inquiry.refs){
      const k=d.evidence.findIndex(x=>x.ref===ref),x=d.evidence[k];if(!x)continue;
      refs.append(btn((k+1)+' · '+x.source+' · '+x.day,()=>locate(k),'chip','link'));
    }
    refs.append(btn('返回交接单',()=>load('show',{question:''}),'small'));
    c.append(refs);
  }
  const local=state.mode==='local';
  const canResolve=agent?d.role==='产品':d.role==='林舟';
  const canPropose=agent?['产品','调研'].includes(d.role):['阿岚','林舟'].includes(d.role);
  const proposals=d.evidence.filter(r=>r.kind==='提案');
  if(proposals.length){
    const options=el('div','offers');
    for(const r of proposals){
      const b=el('section','offer'+(r.content===d.decision?' endorsed':''),
        el('div','spread',strong(r.content),hint(r.author)),el('p','',r.extra.reason));
      const ops=row();
      if(canResolve&&proposals.length>1&&r.content!==d.decision){
        ops.append(btn('确认'+r.content,()=>load('resolve',{choice:r.ref}),'primary compact','tick'));
      }
      if(local&&r.author===d.role){
        ops.append(btn('撤回提案',()=>ask('撤回自己的提案？','依赖它的裁决将一并失效。','确认撤回',()=>load('withdraw',{ref:r.ref}),true),'small danger'));
      }
      if(r.content===d.decision)ops.append(el('span','badge','已采用'));
      if(ops.childElementCount)b.append(ops);
      options.append(b);
    }
    c.append(options);
  }
  if(!state.empty&&canPropose&&local){
    c.append(btn('补充提案',()=>{
      const f=input('提案','',40,'填写候选方案'),reason=input('理由','',100,'为什么选择它？');
      popup('补充一份提案',[field('提案',f),field('理由',reason),hint('新增方案会使旧裁决失效，需要重新确认。')],
        [btn('取消',closePanel,'quiet'),btn('加入讨论',()=>load('propose',{value:f.value,reason:reason.value}),'primary')]);
    },'textButton','plus'));
  }
  for(const [k,v] of d.details){
    if(!agent&&d.precedents&&k.startsWith('往届 · '))continue;
    c.append(el('div','keyValue',strong(k),el('span','',v)));
  }
  if(!agent&&d.work){
    const w=d.work;
    const log=el('section','workLog',el('div','spread',el('h3','','场地与设备检查'),el('span','badge',w.state)));
    for(const e of w.history){
      const i=d.evidence.findIndex(r=>r.ref===e.ref);
      const step=btn('',()=>locate(i),'noteLine');
      step.append(el('span','cite',String(i+1)),el('div','noteBody',hint(e.day+' · '+e.author+' · '+e.kind),el('p','',e.content)),icon('right'));
      log.append(step);
    }
    if(w.owner===d.role){
      const submit=()=>{
        if(w.next!=='complete'||!local){load(w.next);return;}
        const task=input('检查结果','',96,'例如，已试投影并备好转接线');
        popup('提交场地检查结果',[field('检查结果',task),hint('只写工作结论。这条记录将对团队成员可见。')],
          [btn('取消',closePanel,'quiet'),btn('提交复核',()=>{
            if(!task.value.trim()){$('panelError').textContent='请先填写检查结果。';return;}
            load('complete',{value:task.value.trim()});
          },'primary')]);task.focus();
      };
      log.append(btn(({claim:'认领检查',complete:'完成检查',approve:'复核通过'})[w.next],submit,'primary compact','tick'));
    }
    log.append(hint('记录只对本次场地裁决有效。换场地后需重新检查。'));
    c.append(log);
  }
  $('result').append(c);
  if(!agent&&!state.empty&&d.evidence.length&&d.role!=='访客'){
    if(d.drafts)clipBoard(d);
    taskBoard(d);
  }
  if(agent&&!state.empty&&d.evidence.length){
    const received=d.inherited&&d.pending?.recipient===d.role&&d.pending.verified;
    const transfer=box(el('div','spread',el('h3','',d.role+(received?'产出':'预览')),el('span','badge','规则执行')),
      el('p','quote',d.output));
    const ops=row();
    if(d.role!=='写作')ops.append(btn('发送交接单',()=>load('send'),'primary','send'));
    if(d.pending?.recipient===d.role&&d.pending.valid&&!received)ops.append(btn('验收上一份交接单',()=>load('receive'),'outline','shield'));
    if(d.role==='写作'&&d.state==='resolved'&&received)ops.append(btn('导出说明草稿',()=>saveFile('洄声-使用说明草稿.txt',d.output+'\n\n依据\n'+d.evidence.map(r=>r.day+' '+r.source+' '+r.content+' ['+r.ref+']').join('\n')),'outline','arrow'));
    if(ops.childElementCount)transfer.append(ops);
    if(d.pending){
      const p=d.pending;
      transfer.append(hint((p.valid?(p.verified?'已验收':'待验收'):'旧交接单已失效，请重新发送')+'　'+p.sender+' → '+p.recipient+'　·　'+p.count+' 条来源'));
      const meter=p.meter;
      const delta=(meter.delta>=0?'减少 ':'增加 ')+Math.abs(meter.delta)+' B';
      const audit=el('details','tip',el('summary','',icon('link'),'交接单 '+meter.packet+' B · 较完整记录'+delta),
        hint('按 UTF-8 紧凑 JSON 实测。完整记录含原文与元数据 '+meter.full+' B，交接单只传引用和状态。未计接收方重新取证的流量。'),
        hint('每种模式仅保留最新一单，最多 8 条引用、1 KiB。实际发送当天有效，保留最近 12 次收发摘要。'));
      for(const e of [...d.history].reverse())audit.append(el('div','keyValue',strong(e.event),el('span','',e.stamp+'　'+e.sender+' → '+e.recipient+'　'+e.source_count+' 条')));
      transfer.append(audit);
    }
    if(d.role==='写作'&&d.state==='resolved'&&!received)transfer.append(hint('导出前，请由产品角色发送当前交接单，再由写作角色验收。'));
    if(d.packet){
      const p=d.packet;
      const detail=el('details','tip',el('summary','',icon('link'),received?'查看已验收的依据':'查看当前依据预览'),
        hint('存档日期　'+p.day+'　·　协议版本 '+p.version),el('p','codeRefs',p.refs.join(' / ')),
        hint('仅传递引用和状态，接收端重新核对访问权限及来源有效性。最多 8 条，当天有效。'));
      transfer.append(detail);
    }
    transfer.append(hint('调研与产品可提案，产品负责裁决，写作只读共享依据。调研私有笔记不参与交接。'));
    $('result').append(transfer);
  }
}

function showComparison(d){
  const c=d.comparison;
  const mode=c.backend==='search'?(c.groups.length?'同一联网流程，仅将 Search 返回值换为空列表。对照组不额外请求平台。':'本次按要求暂停追问，未向平台发起检索。'):'本机对照，两次使用同一份存档。';
  const top=el('div','spread',el('h2','',c.changed?'同一问题，回答发生变化':'两次回答一致'),btn('收起对照',()=>block.remove(),'small'));
  const block=el('section','box comparison',top,hint(mode),
    el('div','pair',el('div','withData',strong(d.trace.provider+' · '+d.evidence.length+' 条引用'),el('p','',d.answer)),
      el('div','withoutData',strong('空检索 · '+c.without_hits+' 条引用'),el('p','',c.without))));
  block.append(hint(c.task_changed?'受影响的任务　'+c.changes.join('、'):c.changed?'回答有变化，检查到的任务没有改变。':'所检查的任务也没有改变。'));
  const footer=el('div','spread',hint('当前存档 · '+d.progress+' / '+(config.locked?1:config.novice?4:7)+' 项已见差异'),btn('查看验收清单',checklist,'small','link'));
  if(!config.meeting)block.append(footer);
  $('result').prepend(block);
  block.scrollIntoView({block:'nearest'});
}

async function meetingPanel(){
  if(dialogBusy||busy)return;
  if(!config.meeting){
    popup('单独开一场本机交接会',[hint('从迎新日的预置场地分歧开始。新窗口使用独立临时存档，不复制你的现场记录。邀请只在本机有效，结束后清除。'),
      hint('主持人和成员分别在独立窗口操作。每个席位的链接限用一次，两分钟内有效。切勿外发。')],
      [btn('取消',closePanel,'quiet'),btn('创建独立场次',async()=>{
        if(dialogBusy||!current)return;
        dialogBusy=true;
        try{
          const data=await api('/seat',{action:'open',version:current.version,mode:state.mode});
          meetingLink(data.origin,data.ticket,'林舟');
        }catch(e){reportError(e);}finally{dialogBusy=false;}
      },'primary')]);
    return;
  }
  dialogBusy=true;
  try{
    const d=await api('/seat',{action:'status'});
    const body=[hint('同一场交接会，姓名由席位确定。新邀请被接收后，旧席位失效。席位最长保留两小时。')];
    for(const s of d.members){
      const manage=async(action)=>{
        if(dialogBusy)return;
        dialogBusy=true;
        try{
          const result=await api('/seat',{action,person:s.person});
          if(result.ticket)meetingLink(location.origin,result.ticket,s.person);
          else{
            syncChannel?.postMessage('seat-revoked');
            popup('席位已撤回',[hint(s.person+' 不能再读取或更改记录。已导出的资料不受影响。')],[btn('返回席位',meetingPanel,'outline'),btn('完成',closePanel,'primary')]);
          }
        }catch(e){reportError(e);}finally{dialogBusy=false;}
      };
      body.push(el('div','spread',strong(s.person+(s.active?' · 已入席':'')),
        row(btn('邀请'+s.person,()=>manage('invite'),'small'),
        btn('撤销'+s.person,()=>ask('撤回这个席位？','该角色的所有本机邀请和已登入席位都会失效。','撤回席位',()=>manage('revoke'),true),'small danger'))));
    }
    popup('主持人 · 管理本机席位',body,[btn('结束交接会',()=>ask('结束交接会？','关闭本场所有窗口的访问。'+(config.persistent?'指定本机存档将保留。':'未导出的临时记录将清除。'),'确认结束',finish,true),'ghost danger'),btn('完成',closePanel,'primary')]);
  }catch(e){reportError(e);}finally{dialogBusy=false;}
}
function meetingLink(origin,ticket,role){
  const link=el('a','seatLink','打开'+role+'席位');
  link.href=origin+'/#seat='+encodeURIComponent(ticket);
  link.target='_blank';link.rel='noopener noreferrer';
  link.addEventListener('click',()=>setTimeout(closePanel,0),{once:true});
  popup('准备好 '+role+' 的窗口了',[hint('只能用一次，请在两分钟内打开。席位留在这台设备上，不要分享地址。'),link],
    [btn('关闭',closePanel,'quiet')]);
}
function historyBoard(d){
  const rows=d.precedents.slice().reverse();
  const years=Array.from(new Set(rows.map(r=>r.date.slice(0,4))));
  const year=select('决策年份',['全部年份',...years],'全部年份');
  const query=input('查往届', '', 32,'当时决策人、决定、理由或出处');
  const count=el('span','badge passive');count.setAttribute('aria-live','polite');
  const items=el('div','archiveMatches');
  const panel=box(el('div','spread',el('h3','','往届怎么决定的？'),count),
    hint('仅供交接参考。筛选只改变本页显示，导出时仍保留本席位可见的全部往届资料。'),
    row(field('决策年份',year),field('查往届',query)),items);
  function search(){
    const terms=query.value.normalize('NFKC').toLocaleLowerCase().trim().split(/\s+/);
    items.replaceChildren();
    for(const a of rows){
      if(year.selectedIndex>0&&!a.date.startsWith(year.value))continue;
      const line=[a.person,a.source,a.scope,a.decision,a.reason].join(' ').normalize('NFKC').toLocaleLowerCase();
      if(!terms.every(t=>line.includes(t)))continue;
      const idx=d.evidence.findIndex(r=>r.ref===a.ref);
      if(idx<0)continue;
      const source=btn('核对出处 '+(idx+1),()=>locate(idx),'small','link');
      const ops=row(source);
      if(state.mode==='local'&&d.role==='林舟'){
        ops.append(btn('撤回往届记录',()=>ask('撤回《'+a.source+'》中的这一条？',
          a.date+'　'+a.decision+'。交接单会同步更新，已导出的文件不受影响。此操作不可恢复。',
          '确认撤回往届记录',()=>load('remove_archive',{ref:a.ref,consent:true}),true),'small danger'));
      }
      const item=el('section','pastRecord',el('div','spread',strong(a.date+' · '+a.person),hint(a.source)),
        el('p','',a.decision),hint('当时理由　'+a.reason));
      if(a.citation)item.append(verifiedSource(a.citation));
      else if(a.scope)item.append(hint('单位或组别　'+a.scope));
      if(a.scope)ops.append(btn('只问这组',()=>load('show',{question:a.date+' 【'+a.scope+'】 的决定？'}),'small'));
      if(a.parallel)item.append(el('p','pastWarning','同日多份记录，待核对。请清空筛选后对照出处。'));
      item.append(ops);items.append(item);
    }
    const n=items.childElementCount;
    count.textContent=n+' / '+rows.length+' 条';
    if(!n)items.append(hint('没有匹配的往届记录。请换个年份或关键词。'));
  }
  query.oninput=search;year.onchange=search;
  search();return panel;
}
function taskBoard(d){
  const host=d.role==='林舟',local=state.mode==='local';
  const assignments=d.assignments||[];
  const top=el('div','spread',el('h3','','本届分工'),el('span','badge passive',assignments.filter(a=>a.state==='已验收').length+' / '+assignments.length+' 已验收'));
  const panel=box(top);
  function datePicker(name,days){
    const date=input(name);date.type='date';
    date.value=new Date(Date.parse(d.date)+days*86400000).toISOString().slice(0,10);
    return date;
  }
  if(host&&d.assignments){
    top.append(btn('分派新任务',()=>{
      const options=d.task_choices.filter(t=>!assignments.some(x=>x.title===t));
      const person=select('承办人',['阿岚','新成员'],'阿岚');
      const due=datePicker('截止日期',2);due.min=d.date;
      const title=local?input('任务名称',options[0]||'',40):select('任务名称',options,options[0]);
      popup('跟这次裁决一起交接',[field('任务名称',title),row(field('承办人',person),field('截止日期',due)),hint('更换场地后，本批任务失效。每次裁决最多分派八项。仅记录可核实的工作事项。')],
        [btn('取消',closePanel,'quiet'),btn('确认分派',()=>load('assign',{value:title.value,choice:title.value,person:person.value,due:due.value}),'primary')]);
    },'small','plus'));
  }
  if(!assignments.length)panel.append(hint(d.assignments?'负责人可以分派任务。新成员也能接手，提交后由负责人验收。':'待本届场地裁决后再分工。往届决定只供参考。'));
  const names={take:'接手任务',deliver:'提交结果',verify_task:'验收任务',return_work:'退回修改',delegate:'转交他人'};
  for(const job of assignments){
    const list=el('div','workLog',el('div','spread',strong(job.title),el('span','badge',job.state)),
      hint(job.person+' · '+job.due+' 截止'+(job.overdue?' · 已过期':'')));
    const history=el('details','tip',el('summary','',icon('link'),'执行记录 · '+job.history.length+' 条'));
    for(const ref of job.history){
      const i=d.evidence.findIndex(e=>e.ref===ref),r=d.evidence[i];
      history.append(btn(r.author+' · '+r.kind+'　'+r.content,()=>locate(i),'textButton taskLog'));
    }
    list.append(history);
    const buttons=row();
    for(const move of job.actions){
      buttons.append(btn(names[move],()=>{
        const person=job.person==='阿岚'?'新成员':'阿岚';
        const body=[strong(job.title+'　·　'+job.person)];
        if(move==='delegate')body.push(hint('改派给'+person+'，原来的承办人立即失去处理权。'));
        const reason=move==='delegate'||move==='return_work';
        const fieldName=reason?'工作原因':'交付说明';
        const text=input(fieldName,'',96,'只写团队可以核对的事实');
        if(local&&(reason||move==='deliver'))body.push(field(fieldName,text));
        else if(!local)body.push(hint('本次只使用固定的虚构工作记录，不发送个人输入。'));
        if(move==='verify_task'){
          const last=d.evidence.find(r=>r.ref===job.head);
          body.push(el('p','quote',last.content),hint('确认后锁定本项任务。'));
        }
        popup(names[move],body,[btn('取消',closePanel,'quiet'),
          btn('确定'+names[move],()=>load(move,{ref:job.ref,person,reason:text.value,value:text.value}),'primary')]);
      },move==='return_work'||move==='delegate'?'small':'primary compact'));
    }
    if(buttons.childElementCount)list.append(buttons);
    panel.append(list);
  }
  if(host&&local){
    panel.append(row(btn('收录往届决议',()=>{
      const person=input('当时决策人','',16,'脱敏称呼');
      const scope=input('往届单位','',20,'选填，2 至 20 字');
      const source=input('原始出处','',32,'会议名称或文档页码');
      const day=datePicker('决策日',-365);
      const value=input('当时决定','',72),reason=input('当时理由','',96);
      const check=el('input');check.type='checkbox';
      popup('收录为往届档案',[row(field('决策日',day),field('当时决策人',person)),row(field('原始出处',source),field('单位或组别',scope)),
        field('当时决定',value),field('当时理由',reason),el('label','check',check,'我已获准记录并完成脱敏，允许本机社团成员查看。')],
        [btn('取消',closePanel,'quiet'),btn('收录往届档案',()=>load('archive_case',{person:person.value,source:source.value,scope:scope.value,due:day.value,value:value.value,reason:reason.value,consent:check.checked}),'primary')]);
    },'textButton','book'),btn('看校方公开案例',()=>referencePicker(d),'small','book')));
  }
  $('result').append(panel);
  if(d.precedents?.length)$('result').append(historyBoard(d));
}

function networkView(d){
  const a=$('actions'),target=$('result'),net=d.network;
  const tabs=el('div','tabs');
  const open=(project,role)=>load('show',{question:'接力 · '+project,role});
  for(const area of ['展厅','步道','离线馆']){
    tabs.append(btn(area,()=>open(area,'调研'),area===d.area?'selected':''));
  }
  a.append(el('div','spread',tabs,btn('回到共享裁决',()=>visit(7),'small','book')));
  if(!net){
    target.append(box(el('h2','',d.headline),el('p','quote',d.answer)));return;
  }
  const rail=el('div','stations');
  for(const [i,agent] of ['调研','产品','写作'].entries()){
    const active=agent===d.role;
    const stage=btn('',()=>open(d.area,agent),'station'+(active?' active':''));
    stage.setAttribute('aria-pressed',String(active));
    stage.setAttribute('aria-label','查看'+agent+'站');
    stage.append(el('span','ordinal','0'+(i+1)),el('div','',strong(agent),hint(['比较候选','处理分歧','生成说明'][i])),
      el('span','badge'+(i<net.turns?'':' passive'),i<net.turns?'已交付':agent===net.next&&!net.invalid?'待执行':'等待'));
    rail.append(stage);
  }
  const panel=box(el('div','spread',el('h2','',d.headline.startsWith(d.area)?d.headline:d.area+' · '+d.headline),el('span','badge passive','独立进程 · 规则执行')),
    hint(net.brief+'。各子项目可分别确认策略。共享裁决一旦改变，旧记录统一失效。'),rail,el('p','quote',d.answer));
  if(net.turns<3&&!net.invalid&&d.role==='产品'){
    const inputBudget=input('输入预算','12288',5);inputBudget.inputMode='numeric';
    const option=el('details','tip',el('summary','',icon('send'),'按预算连续执行'),
      hint('只在共享裁决与场景建议一致时接续。遇到分歧、适用性待核或预算不足便停下，已完成站点可继续使用。'));
    const est=net.estimate;
    if(net.stop||!est?.steps?.length)option.append(hint(net.stop||est?.stop||'暂时没有可运行的交接。'));
    else{
      const readout=el('p','hint');
      const send=(mode)=>load(mode,{budget:inputBudget.value,ref:net.ticket,consent:true});
      const lean=btn('按精简预算接力',()=>send('lean_relay'),'primary compact'),
            plain=btn('同意按预算接力',()=>send('auto_relay'),'outline compact');
      readout.setAttribute('aria-live','polite');
      const refresh=()=>{
        const bytes=Number(inputBudget.value),valid=/^[1-9]\d{0,4}$/.test(inputBudget.value)&&bytes<=49152;
        function count(mode){
          let n=0,total=0;
          for(const step of est.steps){if(total+step[mode]>bytes)break;total+=step[mode];n++;}
          return n;
        }
        plain.disabled=lean.disabled=!valid;
        readout.textContent=valid?'本次常规可运行 '+count('plain')+' 站，精简可运行 '+count('lean')+' 站。':'请输入 1 到 49152 之间的整数字节数。';
      };
      inputBudget.oninput=refresh;refresh();
      option.append(strong('接下来 '+est.steps.length+' 站　'+est.plain+' → '+est.lean+' 字节'),
        hint(est.steps.map(x=>x.role+' '+x.plain+' → '+x.lean).join('　')),
        hint('本机按当前依据试算。精简时产品站只收编号和判断，写作站再取获准的原文。仍逐项比对，冲突要人工处理。'));
      if(est.stop)option.append(hint('预计停在这里 · '+est.stop));
      option.append(field('本次进程总输入预算（字节）',inputBudget),
        row(btn('刚好够精简版',()=>{inputBudget.value=String(est.lean);refresh();},'chip'),
            btn('少一字节',()=>{inputBudget.value=String(est.lean-1);refresh();},'chip')),
        readout,hint('只计进程收到的输入，含重新取证。协调端试算、输出、网络流量另计。'),
        row(lean,plain));
    }
    panel.append(option);
  }else if(net.turns<3&&!net.invalid&&d.role==='调研'){
    panel.append(btn('进入产品站设置连续执行',()=>open(d.area,'产品'),'outline compact','right'));
  }
  const run=(choice='')=>load('run_agent',{ref:net.ticket,choice});
  const restart=()=>ask('重新调研'+d.area+'？','将清除这一子项目的交接进度，其他子项目与共享资料保留。','重新发起',()=>load('restart_agents',{consent:true}),true);
  if(!net.invalid&&d.role==='产品'&&net.turns===1){
    const choices=el('div','offers');
    for(const [idx,r] of d.evidence.entries()){
      if(r.kind!=='提案')continue;
      const card=el('div','offer'+(net.suggest===r.ref?' endorsed':''),
        el('div','spread',strong(r.content),hint(net.shared===r.ref?'共享裁决':net.suggest===r.ref?'场景建议':'备选')),el('p','',r.extra.reason),
        row(btn('来源 '+(idx+1),()=>locate(idx),'textButton','link'),hint('匹配分 '+net.scores[r.ref])));
      if(net.cautions?.[r.ref])card.append(el('p','pastWarning',net.cautions[r.ref]+'。这项需要人工核对，暂不作场景推荐。'));
      if(!net.shared)card.append(btn('本项目选'+r.content,()=>run(r.ref),'outline compact'));
      choices.append(card);
    }
    panel.append(choices,hint('按需求关键词计分。匹配一项加一，冲突一项减一。平分或分值不为正时不推荐。'));
    if(net.shared)panel.append(btn('按照共享裁决交接',()=>run(),'primary'));
  }else if(net.next==='完成'){
    const sources=el('div','chips',hint('逐句核对'));
    for(const part of net.checks)for(const [n,i] of part.indices.entries())
      sources.append(btn(part.label+(part.indices.length>1?' '+(n+1):'')+' · 来源 '+(i+1),()=>locate(i),'chip'));
    panel.append(sources);
    const exportDraft=btn('导出说明草稿',()=>saveFile('洄声-'+d.area+'-说明草稿.txt',
      '方案依据　'+net.authority+'\n'+d.answer+'\n\n核对来源\n'+d.evidence.map((r,i)=>'〔'+(i+1)+'〕'+r.ref+' · '+r.day+' · '+r.source+' · '+r.content+(r.extra?.reason?'　'+r.extra.reason:'')).join('\n')),'outline','arrow');
    panel.append(row(el('span','badge',net.authority),hint(net.review?'待核对场景适用性':'候选与场景建议相符'),exportDraft));
  }else if(!net.invalid){
    if(net.next!==d.role)panel.append(btn('转到'+net.next+'站',()=>open(d.area,net.next),'primary','right'));
    else panel.append(btn(d.role==='调研'?'运行调研进程':'运行写作进程',()=>run(),'primary','send'));
  }
  target.append(panel);
  if(net.runs.length){
    const costs=box(el('div','spread',el('h3','','三站交接开销'),hint('已核对 '+net.processes+' 个不同进程号')));
    for(const r of net.runs){
      const bar=el('progress');bar.max=Math.max(r.full,r.packet);bar.value=r.packet;bar.setAttribute('aria-label',r.role+'输出包字节数');
      costs.append(el('div','ioLine',el('div','spread',strong(r.role+' · '+(r.role==='写作'?'草稿包':'交接单')+' '+r.packet+' B'),hint('完整证据 '+r.full+' B')),
        bar,hint((r.plain?'精简前 '+r.plain+' B · ':'')+'进程输入 '+r.input+' B，含重新取证 '+r.refetch+' B。输出 '+r.output+' B。'+(r.elapsed_ms==null?'':'进程往返 '+r.elapsed_ms+' 毫秒。'))));
    }
    const z=net.traffic;
    if(z)costs.append(el('div','pastRecord',strong('已完成 '+z.completed_stages+' 站，实际收发 '+z.measured_bytes+' B'),
        hint('输入 '+z.input_bytes+' B ＋ 输出 '+z.output_bytes+' B。精简了 '+z.compressed_stages+' 站的输入。'),
        hint('按相同回包大小计算，原输入方案合计 '+z.baseline_with_same_responses+' B，'+
          (z.saved_bytes>=0?'少传 '+z.saved_bytes:'多传 '+(-z.saved_bytes))+' B。'),
        btn('导出收发统计',()=>saveFile('洄声-接力统计.json',JSON.stringify(z,null,2),'application/json'),'small','arrow')));
    costs.append(hint('仅计算已确认各站的进程输入和输出。重新取证已包含在输入中。1,024 B 限制只适用于交接单或草稿。不含中断、重试、平台网络和模型费用。'));
    target.append(costs);
  }
  if(net.invalid||net.turns){
    const footer=row(hint('每个子项目只保留最新一条进度，七天到期。'));
    if(d.role==='调研')footer.append(btn('重新发起调研',restart,'small danger'));
    else footer.append(btn('回到调研站',()=>open(d.area,'调研'),'small'));
    target.append(footer);
  }
}

async function openMoment(){
  if(!config.trial||busy||dialogBusy||!current||state.mode!=='cloud'||state.empty)return;
  const track=state.track;
  let version=current.version;
  const impact={1:'下次点灯的选择会随心愿改变。',2:'新目标同步影响学习建议、画像和出题。',3:'可在潮汐计划的进展中追问。',
    4:'仅成员可在交接手册中看到。',5:'新目标同步影响学习建议、画像和出题。',6:'最近的错误会影响复习顺序。',7:'调研会把补充事项交给下一位。'};
  function changed(d){
    if(d.version!==version){
      version=d.version;
      for(const id of ['actions','result','trace','provider','message'])$(id).replaceChildren();
      current={version};
      syncChannel?.postMessage(version);
      $('actions').append(btn('重新读取场景',()=>load(),'outline','reload'));
    }
  }
  async function action(name,extra={}){
    if(dialogBusy)return;
    dialogBusy=true;$('panelFoot').inert=true;$('panelBody').inert=true;
    $('panelError').textContent='正在核对状态…';
    try{
      const d=await api('/moment',{track,action:name,version,...extra});
      if(d.version!==version&&['status','draft'].includes(name)){
        changed(d);throw Error('档案有变化，请重新读取场景。');
      }
      changed(d);display(d);
    }catch(e){
      if(name!=='status'){
        try{
          const fresh=await api('/moment',{action:'status',track});
          changed(fresh);display(fresh);
        }catch(_){
          current=null;
          for(const id of ['actions','result','trace','provider'])$(id).replaceChildren();
          $('actions').append(btn('重新读取场景',()=>load(),'outline','reload'));
        }
      }
      reportError(e);
    }finally{dialogBusy=false;$('panelFoot').inert=false;$('panelBody').inert=false;}
  }
  function display(d){
    const body=[strong('T'+track+'　'+impact[track])],foot=[];
    if(d.state==='new'&&!d.text){
      const choices=select('现场虚构样本',d.options,d.options[0]);
      body.push(field('选择一条虚构记录',choices),hint('只发送下一页预览的虚构原文。不会上传本次提问、档案或导入文件。每份存档内每组限发一次，T2 与 T5 共用一组。'));
      foot.push(btn('预览发送原文',()=>action('draft',{choice:choices.value}),'primary'));
    }else if(d.text){
      const agree=el('input');agree.type='checkbox';
      const submit=btn('确认写入 MemoraX',()=>action('publish',{ref:d.ref,consent:agree.checked}),'primary');
      submit.disabled=true;agree.onchange=()=>submit.disabled=!agree.checked;
      body.push(box(hint('即将发送的完整原文 · 常规对话'),el('p','',d.text)),el('label','check',agree,'我同意向 MemoraX 写入上面的虚构记录。可能消耗配额，撤回后云端副本仍可能保留。'));
      foot.push(btn('重新选择',()=>action('status'),'quiet'),submit);
    }else{
      body.push(el('p','',({accepted:d.waiting?'平台仍在处理。请稍后再查，不必再次发送。':'平台已受理，确认处理完成后才能检索。',
        ready:'写入任务已处理。重读场景时再检索并核对原文，未通过核对的内容不会被引用。',uncertain:'暂时无法确认平台是否收到记录。已停止重复提交。',
        rejected:'平台退回了请求（422，参数不符）。没有取得写入回执，不会再次发送。本次回答仍使用核对过的原有资料。',
        detached:'已清除本机使用凭据，未执行云端删除。可以回到场景复查。'})[d.state]));
      if(d.state!=='detached')foot.push(btn('撤回本机使用权',()=>ask('撤回本机使用权？',
        '将移除本机引用及其关联结果，云端副本仍可能保留。这组资料不会重新提交。','仅撤回本机',()=>action('detach',{consent:true}),true),'small danger'));
      if(d.state==='accepted')foot.push(btn('检查写入状态',()=>action('confirm'),'primary','reload'));
      else foot.push(btn(d.state==='detached'?'复查主场景':'重读主场景',()=>load(),'primary','reload'));
    }
    popup('现场记忆 · MemoraX',body,foot);
  }
  await action('status');
}

function clueDialog(d,refine=false){
  const k=input('记得的线索',d.clue?.terms||'',82,'例如 港区 信号 地图');
  const t=select('时间范围',['不限','上周','上月','近7天','近30天','近90天','昨天','今天','自选日期'],d.clue?.when||'不限');
  const s=select('资料来源',['不限','日记','群聊','笔记','纪要'],d.clue?.source||'不限');
  const dates=['起始日期','截止日期'].map((label,i)=>{const f=input(label);f.type='date';f.max=d.date;f.value=d.clue?.window[i]||d.date;return f;});
  const range=row(...dates.map((f,i)=>field(i?'截止日期':'起始日期',f)));
  if(d.clue?.when?.includes('-')) t.value='自选日期';
  t.onchange=()=>{range.hidden=t.value!=='自选日期';};t.onchange();
  const phrase=input('必须包含的原话','',30,'选填，例如 没有信号');
  const go=()=>{
    const exact=phrase.value.trim(),q=k.value.trim();
    if(/["“”「」|]/.test(exact)){$('panelError').textContent='只填原文片段，不要加引号或竖线。';phrase.focus();return;}
    const words=[q,exact?'“'+exact+'”':''].filter(Boolean).join(' ');
    if(!words){k.focus();return;}
    if(words.length>82){$('panelError').textContent='线索与引号合计不超过 82 字。请删去不确定的词。';return;}
    const interval=t.value==='自选日期'?dates.map(f=>f.value).join('至'):t.value;
    if(t.value==='自选日期'&&(!dates[0].value||!dates[1].value||dates[0].value>dates[1].value)){
      $('panelError').textContent='请检查两个日期，结束日不能早于起始日。';return;
    }
    load('show',{question:['循线找',interval,s.value,words].join('|'),previous:''});
  };
  const body=[field('记得的线索',k)];
  if(refine){
    body.push(field('必须包含的原话',phrase),hint('保留已有线索，原话按完整片段匹配。没有把握就留空。'));
    if(d.evidence.length){
      const choices=row(hint('沿这页出处筛选'));
      for(const src of new Set(d.evidence.map(r=>r.source)))choices.append(btn('只看'+src,()=>{s.value=src;s.focus();},'chip'));
      for(const date of new Set(d.evidence.map(r=>r.day)))choices.append(btn(date,()=>{
        t.value='自选日期';t.onchange();dates.forEach(f=>f.value=date);dates[0].focus();
      },'chip'));
      body.push(choices);
    }
  }else body.push(row(...['港区 信号 地图','“港区” -复测','图书馆'].map(v=>btn(v,()=>{k.value=v;k.focus();},'chip'))));
  body.push(row(field('时间范围',t),field('资料来源',s)),range,
    hint('用空格分开线索。只记得两个字也能找，散字候选需核对。用 “码头维修” @乔安 -“待确认” 限定原话、署名与排除词。'));
  popup(refine?'再加一条线索':'不记得项目名？',body,
    [btn('取消',closePanel,'quiet'),btn('查找原文',go,'primary','search')]);
  onEnter(k,go);onEnter(phrase,go);(refine?phrase:k).focus();
}

function handoverQuestion(d){
  const text=input('交接问题',d.question||'',90,'例如，去年谁定的场地？');
  const query=()=>{
    if(!text.value.trim()){text.focus();return;}
    load('show',{question:text.value.trim()});
  };
  const choices=el('div','chips');
  for(const use of ['今年场地谁定的？','三年前为什么选那里？','我要接手什么？','有什么教训？']){
    choices.append(btn(use,()=>{text.value=use;query();},'chip'));
  }
  for(const a of (d.precedents||[]).filter(r=>r.scope).slice(-3)){
    choices.append(btn(a.date+' · '+a.scope,()=>{text.value=a.date+' 【'+a.scope+'】 的安排？';query();},'chip'));
  }
  popup('问交接记录',[field('本席位可见的决议、分工和教训',text),choices,
    hint('只在本机理解这些问法，不保存问题。按年份检查往届，默认查本届。没有依据时不代答。')],
    [btn('取消',closePanel,'quiet'),btn('带出处回答',query,'primary')]);
  onEnter(text,query);text.focus();
}
function clipBoard(d){
  const host=d.role==='林舟';
  const top=el('div','spread',el('h3','','从群聊到交接单'),el('span','badge passive','待核 '+d.drafts.length));
  const card=box(top,hint('阿岚只摘录一条已获授权的工作消息，林舟复核后新成员才可见。改换场地后不沿用。'));
  if(!host)card.append(btn('整理工作消息',()=>clipForm(d),'small','book'));
  if(host&&!d.drafts.length)card.append(hint('暂无待核内容。请由阿岚整理原文。'));
  for(const r of [...d.drafts,...d.evidence.filter(r=>r.kind==='已核摘录')]){
    const x=r.extra,pending=r.kind==='待核摘录',actions=row();
    const conflict=d.conflicting_clips?.[r.ref];
    if(pending&&host&&!conflict)actions.append(btn('核对后收录',()=>load('clip_approve',{ref:r.ref}),'primary compact','tick'));
    if(pending&&host)actions.append(btn('不收录并删除',()=>load('clip_reject',{ref:r.ref}),'small danger'));
    if(pending&&!host)actions.append(btn('取消送审',()=>ask('撤下这条待核消息？','取消成功后，这条消息会从待核列表移除。如果负责人刚刚收录了它，请重新读取，再点“撤回工作摘录”。已导出的副本不受影响。','确认取消送审',()=>load('clip_cancel',{ref:r.ref}),true),'small danger'));
    if(!pending)actions.append(btn('撤回工作摘录',()=>ask('撤回这一条摘录？','从本机团队档案和交接单中移除。已导出的副本不受影响。','确认撤回',()=>load('clip_revoke',{ref:r.ref}),true),'small danger'));
    card.append(box(hint([r.kind,x.reason,x.due,x.step,x.person,r.source].join(' · ')),el('p','',r.content),conflict?el('p','pastWarning',conflict):null,actions));
  }
  $('result').append(card);
}
function clipForm(d){
  const f=el('textarea');f.rows=5;f.maxLength=6000;f.setAttribute('aria-label','工作消息');
  const demo='昨天 11:00 乔安: 我焦虑失眠。\n昨天 11:01 易溪: 决定安排侧门分流。\n今天 09:31 闻溪: 乔安负责疏散引导。\n今天 10:00 乔安: 踩坑：投影接口不匹配。';
  const prev=async()=>{
    if(dialogBusy)return;
    const value=f.value;dialogBusy=true;$('panelFoot').inert=true;
    try{
      const out=await api('/demo',{track:4,role:d.role,version:d.version,action:'clip_preview',value});
      if(out.version!==d.version||current?.version!==d.version)throw Error('资料变更，请重新读取。');
      const body=[hint('跳过 '+out.omitted+' 行不明或不宜收录的内容。只保存你选择并获准收录的原文。')];
      for(const r of out.choices)body.push(box(strong(r.type+' · 第 '+r.line+' 行'),hint([r.person,r.date,r.clock].join(' · ')),el('p','',r.text),
        btn('已获授权，仅送审第 '+r.line+' 行',()=>load('clip_submit',{choice:String(r.line),value,consent:true}),'small')));
      popup('逐条核对',body,[btn('关闭',closePanel,'quiet')]);
    }catch(e){reportError(e);}finally{dialogBusy=false;$('panelFoot').inert=false;}
  };
  popup('整理工作消息',[hint('仅在本机处理。每行写日期、时刻、化名和消息。请使用虚构样本，先移除个人内容。'),
    field('工作消息',f),btn('填入虚构工作消息',()=>{f.value=demo;},'chip')],[btn('取消',closePanel,'quiet'),btn('预检工作消息',prev,'primary')]);
}

function bridgeDialog(d){
  const host=d.role==='林舟';
  const transfer=(label,value='')=>{
    const f=el('textarea');f.setAttribute('aria-label',label);f.value=value;f.rows=2;
    f.maxLength=27000;f.spellcheck=false;f.autocomplete='off';
    if(value){f.readOnly=true;f.onfocus=()=>f.select();}
    return f;
  };
  const copy=(label,text)=>{
    const f=transfer(label,text),b=btn('复制'+label,async()=>{
      f.select();
      try{await navigator.clipboard.writeText(text);b.textContent='已复制';}
      catch(e){$('panelError').textContent='已选中，请按 Ctrl+C 复制。';}
    },'small');
    return el('div','field',field(label,f),row(b, label==='接收码'?null:btn('另存'+label,()=>saveFile('洄声-'+label+'.txt',text),'small','arrow')));
  };
  const take=(label,f)=>{
    const file=el('input');file.type='file';file.accept='.txt';file.setAttribute('aria-label','读取'+label);
    file.onchange=async()=>{
      const src=file.files[0];if(!src)return;
      if(src.size>27000){$('panelError').textContent='交接文件过大。';f.value='';return;}
      f.value=(await src.text()).trim();
    };
    return el('div','field',field('粘贴'+label,f),field('或选取'+label+'文件',file));
  };
  const post=async(action,fields,next)=>{
    if(dialogBusy)return;
    dialogBusy=true;$('panelFoot').inert=true;
    try{
      const result=await api('/demo',{track:4,role:d.role,mode:'local',action,version:d.version,...fields});
      if(result.version!==current?.version)throw Error('资料已更新，请重新核对。');
      next(result);
    }catch(e){reportError(e);}
    finally{dialogBusy=false;$('panelFoot').inert=false;}
  };
  const review=(r)=>{
    const x=r.card;
    return box(strong('迎新日 · '+x.decision),hint(x.date+' · '+x.reason+' · '+x.reference),
      strong('新成员待办 '+x.tasks.length),...x.tasks.map(t=>el('p','',t.name+' · '+t.status+' · '+t.due)),
      strong('已核摘录 '+x.notes.length),...x.notes.map(t=>el('p','',t.kind+' · '+t.text)));
  };
  const cancel=btn('关闭',closePanel,'quiet');
  const privacy=()=>hint('仅用虚构内容。接收码相当于本次钥匙，请当面核对接收人，用独立可信渠道传码。交接件和码分开保管，离线副本发出后不能远程撤销。');
  const verify=()=>{
    const f=transfer('回执');
    popup('3 / 3　核对回执',[take('回执',f),hint('只有未超时、本次资料版本完全一致的回执有效。只说明持码方确认收到，不代表任务完成。')],
      [cancel,btn('核对当前版本',()=>post('pair_verify',{value:f.value},()=>popup('已核对本版回执',[hint('本次会话临时显示，资料变更或十分钟后失效。')],[btn('返回交接单',()=>{closePanel();load();},'primary')])),'primary')]);
  };
  const stop=()=>btn(host?'撤销邀请':'中止接收',()=>post(host?'pair_void':'pair_cancel',{},()=>{closePanel();load();}),'quiet');
  const release=(preview,offer='')=>{
    const input=transfer('取件申请');
    popup('再次核对后放行',[...(offer?[copy('邀请件',offer)]:[]),
      hint('邀请里不含交接原文。新成员凭邀请返回申请，你可以在放行前撤销。改判、撤回或换人后须重来。'),
      review(preview),take('取件申请',input),
      hint('点击放行会生成含原文的交接件。此后已发出的副本不能收回。请在两分钟内完成接收和回执。')],
      [stop(),btn('确认本版并放行',()=>post('pair_release',{value:input.value,consent:true},res=>
        popup('交给新成员',[copy('放行件',res.sealed),
          hint('按本机时钟还剩约 '+res.seconds+' 秒。请将放行件与接收码分开交付，新成员需要回传回执。')],
          [cancel,btn('收回执',verify,'primary')])),'primary')]);
  };
  const collect=(request='')=>{
    const f=transfer('放行件');
    popup('等待负责人放行',[...(request?[copy('取件申请',request)]:[]),hint('先将申请交还负责人。收到放行件后，请尽快核对原文并回传回执。'),
      take('放行件',f)],[stop(),btn('核对放行件',()=>post('pair_receive',{value:f.value},out=>
        popup('核对交接内容',[review(out),hint('只读查看。不会覆盖自己的交接档案。')],
          [stop(),btn('确认收到，生成回执',()=>post('pair_ack',{consent:true},x=>
            popup('将回执交还负责人',[copy('回执',x.ack),hint('本次收到不代表工作已完成。')],[cancel])),'primary')])),'primary')]);
  };
  const request=(code='')=>{
    const f=transfer('邀请件');
    popup('核对邀请并申请取件',[...(code?[copy('接收码',code)]:[]),privacy(),hint('请负责人选择“只发邀请”，不要提前发送含原文的交接件。'),take('邀请件',f)],
      [stop(),btn('生成取件申请',()=>post('pair_request',{value:f.value},r=>collect(r.request)),'primary')]);
  };
  if(host){
    const f=input('新成员接收码','',64,'由新成员单独提供');f.type='password';f.autocomplete='off';
    post('pair_preview',{},out=>popup('1 / 3　核对交接范围',[review(out),privacy(),field('新成员接收码',f),
      box(strong('资料还可能变动？'),hint('先发不含原文的邀请，收到申请后复查再放行。下方直接封装会立即发出内容。'),
        row(btn('只发邀请',()=>post('pair_reserve',{value:f.value,consent:true},x=>release(out,x.invite)),'small','link'),
          d.awaiting_request?btn('继续处理申请',()=>release(out),'small'):null))],
      [btn('作废待核回执',()=>post('pair_void',{},()=>{closePanel();load();}),'quiet'),btn('已有回执',verify,'outline'),
       btn('确认范围并封装',()=>post('pair_seal',{value:f.value,consent:true},r=>popup('2 / 3　交给新成员',[copy('交接件',r.sealed),privacy()],[cancel,btn('收回执',verify,'primary')])),'primary')]));
    return;
  }
  const open=(code='')=>{
    const f=transfer('交接件');
    popup('2 / 3　等待主持人交接',[...(code?[copy('接收码',code)]:[]),privacy(),take('交接件',f)],
      [btn('中止接收',()=>post('pair_cancel',{},closePanel),'quiet'),
       btn('打开只读预览',()=>post('pair_open',{value:f.value},out=>popup('3 / 3　新成员核对',[review(out),hint('只读快照，不写入本机当前场地。关闭后需重新申请。')],
         [cancel,btn('已核对，生成回执',()=>post('pair_ack',{consent:true},x=>popup('请将回执带回主持人',[copy('回执',x.ack),hint('主持人还需对照最新资料确认。')],[cancel])),'primary')])),'primary')]);
  };
  popup('1 / 3　接收跨档案交接',[box(strong('由负责人再次放行'),hint('先拿接收码，再用邀请件申请。只在负责人复核后才能看到原文。'),
    row(btn('为邀请生成接收码',()=>post('pair_start',{},x=>request(x.code)),'small','link'),
      btn('已有邀请件',()=>request(),'small'),d.waiting_for_release?btn('继续等放行件',()=>collect(),'small'):null)),
    hint('在另一份独立运行的洄声中切换林舟，确认场地后选择「离线交接与回执」。两端无需联网。接收码仅有效十分钟，重新生成后旧码失效。'),privacy()],
    [cancel,btn('已有接收码',()=>open(),'outline'),btn('生成一次接收码',()=>post('pair_start',{},x=>open(x.code)),'primary')]);
}

function fogChapter(d){
  const f=d.fog;
  const c=box(el('div','eyebrow','第三个约定　/　雾夜归航'),el('div','spread',el('h2','',f.route||'雾来了'),el('span','badge passive','潮汐信 · '+f.trust)),
    el('p','quote',f.line));
  if(f.stage==='ask'){
    const fieldText=input('雾夜约定','',28,'咱们换个班吧');
    const promise=value=>load('fog_promise',{value,consent:true});
    const choices=row(...['守灯','鸣铃'].map(s=>btn('我答应'+s,()=>promise('我答应'+s),'outline')));
    const reply=value=>load('fog_reply',{question_id:f.parent,value,consent:true});
    const offer=f.offer;
    c.append(hint('你还没有答应。点选后只记分工或休息，不保留原句。到 '+offer.expires+' 随潮汐信一起淡出。'),
       row(btn('照约 · '+offer.signal,()=>reply('照约'),'primary'),btn('和洄声换班',()=>reply('换班'),'outline'),
          btn('今晚先休息',()=>reply('休息'),'quiet')));
    const review=el('details','tip',el('summary','',icon('link'),'她为什么这样安排？'),hint(offer.why));
    const links=row();
    for(const ref of offer.refs){
      const idx=d.evidence.findIndex(x=>x.ref===ref);
      if(idx>=0)links.append(btn(d.evidence[idx].kind,()=>locate(idx),'small','link'));
    }
    review.append(links);
    const scenario=el('div',''),rehearse=act=>{
      const pair=f.rehearsal.filter(p=>p.deed===act);
      scenario.replaceChildren(el('div','pair',...pair.map(p=>el('div',p.pledge===act?'withData':'withoutData',
         strong(p.reply+' · '+p.route),hint('你'+p.pledge+'，洄声'+p.partner),el('p','',p.line)))));
    };
    rehearse('守灯');
    const test=el('details','tip',el('summary','',icon('star'),'一件事，两种约定 · 只预演'),
        hint('两边用相同的回执和同一个行动，只改事先约好的分工。预演不会写入记忆。'),
        row(btn('都去守灯',()=>rehearse('守灯'),'small'),btn('都去鸣铃',()=>rehearse('鸣铃'),'small')),scenario);
    c.append(review,test,choices);
    if(state.mode==='local'){
      const hear=async()=>{
        const value=fieldText.value.trim();
        if(!value){fieldText.focus();return;}
        if(dialogBusy||!current)return;
        dialogBusy=true;
        try{
          const proposal=await api('/demo',{track:1,mode:'local',version:d.version,action:'fog_check',question_id:f.parent,value});
          if(proposal.version!==current?.version)throw Error('邀请已变化，请重新读取。');
          const yes=proposal.understood;
          const line=yes?(proposal.decision==='休息'?'你今晚想先休息。我可以请阿汐来。':
              '你负责'+proposal.decision+'，我负责'+proposal.partner+'。我听对了吗？'):'我还拿不准你的意思。今晚可以换班，也可以先不答应。';
          const confirm=()=>{
            if(proposal.reply==='自己约定')promise('我答应'+proposal.decision);
            else reply(proposal.reply);
          };
          const other=offer.signal==='守灯'?'鸣铃':'守灯';
          popup('洄声先复述',[el('p','quote','「'+line+'」'),hint('原话不保存。只有选定分工或休息，才会写进航海日志。'),
            row(btn('我来'+offer.signal,()=>reply('照约'),'small'),btn('我来'+other,()=>reply('换班'),'small'),
               btn('我先休息',()=>reply('休息'),'small'))],
            [btn('先不答应',()=>{closePanel();fieldText.focus();},'quiet'),...(yes?[btn('对，就这样约定',confirm,'primary')]:[])]);
        }catch(e){reportError(e);}
        finally{dialogBusy=false;}
      };
      c.append(field('也可以自己说一句',fieldText),row(btn('请洄声先复述',hear,'small','chat'),
         btn('按这句话约定',()=>promise(fieldText.value),'textButton')));
      onEnter(fieldText,hear);
    }
  }
  if(f.stage==='choose'){
    c.append(row(btn('护住灯芯',()=>load('fog_light'),'primary'),btn('拉响铜铃',()=>load('fog_bell'),'outline')));
    c.append(el('details','tip',el('summary','',icon('star'),'在同一份记忆上预演两个结局'),
      el('div','pair',...f.paths.map(p=>el('div',p.act===f.pledge?'withData':'withoutData',strong(p.act+' · '+p.route),el('p','',p.line))))));
  }
  if(f.stage==='rest'){
    const note=d.evidence.find(e=>e.ref===f.ref);
    if(note)c.append(btn('撤回休息的决定',()=>eraseRecord(note),'small'));
  }
  if(f.stage==='done'||f.stage==='rest')c.append(btn('回到陪伴页问起雾夜',()=>visit(2,'还记得雾夜吗'),'outline','chat'));
  if(f.ref&&f.stage!=='rest')c.append(btn('看当时的约定',()=>locate(d.evidence.findIndex(x=>x.ref===f.ref)),'small','link'));
  return c;
}

function spanDialog(d){
  const slot=select('撤回哪类画像',['目标','偏好','称呼','进展','牵挂'],'目标');
  const preview=async()=>{
    if(dialogBusy)return;
    dialogBusy=true;$('panelFoot').inert=true;
    try{
      const pick=slot.value;
      const p=await api('/demo',{action:'span_preview',track:5,version:d.version,mode:'local',slot:pick});
      if(p.version!==current?.version)throw Error('存档已有变化，请重新读取。');
      const body=[strong(p.distinct?'第 '+p.days.join('、')+' 天 · '+p.copies+' 份本机画像':'本机没有这一类画像。'),
        el('p','',p.distinct?'这将清理 '+p.distinct+' 条不同来源，包含早期对照和关联期限。若撤回目标，关联提醒也会取消。':'可以返回另选一个类别。'),
        hint('这个操作无法撤销。不会移除独立事件、边界、导出的文件或云端副本。联网现场目标需另外撤回本机使用权。')];
      const buttons=[btn('返回选择',()=>spanDialog(d),'quiet')];
      if(p.distinct)buttons.push(btn('确认跨日撤回'+pick,()=>load('span_forget',{slot:pick,consent:true}),'destructive','trash'));
      popup('核对「'+pick+'」的撤回范围',body,buttons);
    }catch(e){reportError(e);}finally{dialogBusy=false;$('panelFoot').inert=false;}
  };
  popup('跨日撤回',[field('撤回哪类画像',slot),hint('检查第 1、7、30 天的同类记录。选择后可以先查看范围。')],
    [btn('取消',closePanel,'quiet'),btn('查看撤回范围',preview,'primary')]);
}

function ownQuestions(r,version,scope){
  const tracks=['T2 陪伴','T3 笔记','T6 练习',...(!current.novice?['T1 灯塔']:[])];
  const primary=r.topic==='灯塔'?'T1 灯塔':r.topic==='换元法'?'T6 练习':r.topic?'T3 笔记':'T2 陪伴';
  const sample=primary==='T3 笔记'?r.topic+'有什么记录':primary==='T6 练习'?'我的学习月历':
    primary==='T1 灯塔'?'今夜该谁值守':r.slot==='称呼'?'我叫什么名字':r.slot==='牵挂'||r.slot==='进展'?'我回来了':'今天学什么';
  const questions=[],container=el('div',''),extra=btn('再加一问',()=>add('T2 陪伴',''),'small','plus');
  const add=(track,value)=>{
    if(questions.length>=4)return;
    const n=questions.length+1, where=select('第 '+n+' 问场景',tracks,track);
    const q=input('第 '+n+' 问',value,140,'只提问，不放入个人资料');
    const wrap=el('div','tip',row(strong('第 '+n+' 问'),where),q);
    container.append(wrap);questions.push({where,q});extra.disabled=questions.length>=4;
  };
  add(primary,sample);
  const edit=()=>popup('用自己的问题核对',[hint('可写 1 至 4 个问题。这里仅读取本人本机记录，边界始终生效。空行会跳过。'),
     container,extra,hint('每次从当前档案重新问。T1 显示当前剧情，T6 可用“分数阶梯”“我的学习月历”等入口。')],
     [btn('取消',closePanel,'quiet'),btn('只预演，不撤回',read,'primary')]);
  const read=async()=>{
    if(dialogBusy||current?.version!==version)return;
    const items=questions.map(({where,q})=>({track:Number(where.value[1]),question:q.value.trim()})).filter(x=>x.question);
    try{
      dialogBusy=true;
      const data=await api('/demo',{track:5,mode:'local',action:'question_trial',version,ref:r.ref,items});
      if(current?.version!==version||!$('panel').open||!container.isConnected)return;
      const parts=[hint('本次只预演。右侧暂时不使用所选来源和依赖项，其他资料不变。')];
      data.trials.forEach((x,i)=>parts.push(box(strong((i+1)+' · T'+x.track+'　'+items[i].question),
        el('div','pair',el('div','withData',strong('现在 · '+x.count+' 条引用'),el('p','',x.before)),
          el('div','withoutData',strong('暂不使用 · '+x.remaining+' 条引用'),el('p','',x.without))),
        hint([x.answer_changed?'回答有变':'回答相同',x.action_changed?'安排或检索结果有变':'安排相同',x.references_changed?'来源有变':'来源相同'].join(' · ')))));
      parts.push(hint('若确认，将从本机撤回「'+(r.slot||r.kind)+'」及关联记录，共 '+scope.count+' 条。无法撤销。重开后自动重问，仅保留统计。云端和导出文件不变。'));
      popup('预演结果 · 尚未撤回',parts,[btn('返回改问题',edit,'quiet'),btn('保留原记录',closePanel,'outline'),
        btn('确认撤回并重问',()=>load(r.slot?'forget':'erase',{ref:r.ref,...(r.slot?{slot:r.slot}:{}),items,consent:true}),'destructive')]);
    }catch(e){reportError(e);}finally{dialogBusy=false;}
  };
  edit();
}

function combineSources(d){
  const panel=el('div','cutLab'),checks=[];
  const intro=hint('选 1 至 5 条引用。每次暂时拿掉不同组合和依赖记录，再看同一个问题。只影响这次试验。');
  const count=el('p','cutCount');
  const run=btn('检查全部组合',read,'primary');
  const refresh=()=>{
    const n=checks.filter(x=>x.checked).length;
    count.textContent=n?'已选 '+n+' 条 · 将核对 '+(2**n-1)+' 种组合':'请至少选一条引用';
    run.disabled=!n;
    checks.forEach(x=>{x.disabled=n>=5&&!x.checked;});
  };
  panel.append(intro,count);
  for(const [i,e] of d.evidence.entries()){
    const x=el('input');
    x.type='checkbox';x.checked=i<5;x.onchange=refresh;
    const id=String(i+1).padStart(2,'0');
    x.setAttribute('aria-label','选择第 '+(i+1)+' 条引用');
    checks.push(x);
    panel.append(el('label','cutCheck',x,el('div','',strong(id+'　'+e.kind+'  ·  '+e.source),hint(e.content))));
  }
  refresh();
  const choose=()=>popup('一起拿掉会怎样？',[panel,hint('仅核对当前身份可见的出处。联网时会重新读取本题所需的资料，各种组合共用这次读取。')],
      [btn('返回',closePanel,'quiet'),run]);
  async function read(){
    if(dialogBusy||!current||current.version!==d.version)return;
    const pick=checks.flatMap((c,i)=>c.checked?[i]:[]);
    const req={action:'combine',track:d.track,mode:state.mode,question:d.question,previous:state.previous,
           version:d.version,role:d.role,items:pick.map(i=>d.evidence[i].ref)};
    if(d.track===3&&d.anchor?.ref)req.anchor=d.anchor.ref;
    try{
      dialogBusy=true;run.disabled=true;
      count.textContent='正在用同一批依据逐组核对…';
      const a=await api('/demo',req);
      if(!panel.isConnected||!$('panel').open||current?.version!==a.version)return;
      const area=el('div','cutLab');
      const numbers=ids=>ids.map(x=>String(pick[x-1]+1).padStart(2,'0')).join(' + ');
      const e=a.export;
      const metrics=el('div','cutStats');
      for(const [n,t] of [[e.tested,'核对组合'],[e.changed,'结果有变'],[e.joint,'需一起拿掉']])
        metrics.append(el('div','',strong(String(n)),hint(t)));
      area.append(metrics,strong('当前 · '+a.baseline),hint(pick.map(i=>String(i+1).padStart(2,'0')+' '+d.evidence[i].kind).join('　')));
      if(a.repeated.length)area.append(hint('同项目、同类同文的出处　'+a.repeated.map(numbers).join('，')+'。不能因此认定是独立证明。'));
      const summary=a.minimal.length?'拿掉以下任一组会改变'+a.axis+'，每组只拿掉其中一部分，结果都保持不变。':'所选范围内，暂时拿掉这些出处不会改变'+a.axis+'。';
      area.append(el('div','studyPlan',summary,...(a.minimal.length?[el('div','cutMin',...a.minimal.map(g=>el('span','badge passive',numbers(g))))]:[])));
      area.append(hint('逐行展开查看试验后的回答。只说明当前问题和身份下的结果，不能据此推断现实因果。'));
      for(const x of a.trials){
        const caption=x.changed?a.axis+'变化':x.answer_changed?'回答变化':x.details_changed?'明细变化':x.sources_changed?'仅引用变化':'无变化';
        const q=el('details','cutTrial',el('summary','',strong('拿掉 '+numbers(x.indices)),
          el('span','badge'+(x.minimal?'':' passive'),caption),icon('down')),
          el('div','sourceDetail',strong(x.summary),el('p','quote',x.answer+(x.truncated?'…':'')),
          hint('减少 '+x.lost+' 条，补入 '+x.gained+' 条。剩 '+x.hits+' 条。'+(x.truncated?'这里只显示前 320 字。':''))));
        area.append(q);
      }
      area.append(hint('本次没有删除或写入资料。导出只保留统计。'));
      popup('组合核对 · '+a.axis,[area],[btn('重选出处',choose,'quiet'),btn('导出组合统计',()=>saveFile('洄声-组合统计.json',JSON.stringify(e,null,2),'application/json'),'small'),btn('完成',closePanel,'primary')]);
    }catch(e){if(panel.isConnected)reportError(e);}finally{dialogBusy=false;refresh();}
  }
  choose();
}
