'use strict';
function stepView(d){
  $('scene').textContent='换元法 · 分步复盘';
  const target=$('result'),data=d.diagnostic;
  $('actions').append(btn('回到错题本',()=>visit(6),'small','book'));
  if(!state.empty&&state.mode==='local')$('actions').append(btn('试用记录',trialNotes,'small'));
  if(!data){
    target.append(box(el('h2','',d.headline),el('p','quote',state.empty?'没有可读取的练习依据。':d.answer)));
    if(d.can_begin)target.append(btn('从换元法开始',()=>ask('保存自选起点？','仅保存你想练习换元法的选择。它不会计作一次错误。','保存起点',()=>load('choose_topic',{consent:true})),'primary'));
    return;
  }
  $('actions').append(btn('我的学习月历',()=>visit(6,'我的学习月历'),'small','book'));
  const title=el('div','spread',el('h2','','这次关注「'+data.focus+'」'),el('span','badge',data.retest?'到期复测':'分步复盘'));
  if(data.worked){
    if(['端点代换','微分系数','积分计算'].includes(data.focus))$('actions').append(btn('换个问法自测',()=>visit(6,'换个问法自测'),'outline compact','study'));
    const w=data.worked;
    const openWorked=()=>{
      const idx=d.evidence.findIndex(r=>r.ref===w.ref);
      const blocks=[el('p','quote',w.exercise)];
      for(const [i,text] of w.lines.entries()){
        const label=['保留起止顺序','把 dx 单独写出来','终点值减去起点值'][i];
        const highlight=['端点代换','微分系数','积分计算'][i]===w.focus;
        blocks.push(el('div','workedLine'+(highlight?' markStep':''),strong((i+1)+'　'+label),
          el('p','',text)));
      }
      blocks.push(hint('复盘重点 · '+w.focus+'　'+w.advice),hint('这是上题的参考解法。没有保存你填写的数值，也不改变当前题的提示状态。'));
      const actions=[];
      if(idx>=0)actions.push(btn('查看上题记录',()=>{closePanel();locate(idx);},'outline'));
      actions.push(btn('回到复盘',closePanel,'primary'));
      popup('上题推导 · '+w.date,blocks,actions);
    };
    $('actions').append(btn('对照上题推导',openWorked,'outline compact','book'));
  }
  const panel=box(title);
  const stats=el('div','stepStats');
  for(const [name,n] of [['确认作答',data.attempts],['独立完成',data.independent],['提示后完成',data.assisted],['核对后完成',data.revised]])
    stats.append(el('div','',strong(String(n)),hint(name)));
  panel.append(stats,hint('自行改判 '+data.corrections+' 次。核对发现差异后改对的练习单列，不算独立完成。'));
  if(data.recent.length){
    const recap=el('details','tip',el('summary','',icon('book'),'最近 '+data.recent.length+' 次复盘'));
    data.recent.forEach(r=>recap.append(hint([r.day,r.result,r.focus].join(' · '))));
    panel.append(recap);
  }
  if(data.issues&&Object.keys(data.issues).length){
    const notes=el('div','chips',hint('已确认的卡点'));
    Object.entries(data.issues).forEach(([k,v])=>notes.append(el('span','badge passive',k+' × '+v)));
    panel.append(notes);
  }
  if(!data.task){
    panel.append(el('p','quote',d.answer),hint('连续独立完成 '+data.streak+' 次。复测间隔依次为 1、3、7、14 天。实际作答后才计入这份记录。'));
    target.append(panel);
    return;
  }
  const t=data.task;
  const [a,b,lo,hi,n]=t.coeff;
  const formula=el('div','integral',el('span','limits',el('span','integralSign','∫'),el('sup','',String(hi)),el('sub','',String(lo))),
    el('span','', '('+t.variable+')'+t.power+' dx'),el('span','substitution','u = '+t.variable));
  formula.setAttribute('role','img');formula.setAttribute('aria-label',t.exercise);
  const inputs=[input('新端点','',28,'例如 1, 5'),input('微分系数','',20,'整数或分数'),input('积分总值','',20,'精确数值')];
  inputs[0].placeholder='起点, 终点';
  const labels=[['代入端点','x = '+lo+' 和 '+hi+' 对应的 u，保留原顺序。'],['转换微分','dx 是 du 的多少倍？'],['求出总值','写出原定积分的值。小数必须精确，也可以用分数。']];
  const form=box(el('div','eyebrow','定积分 · 换元法'),formula);
  labels.forEach(([k,text],i)=>form.append(el('label','stepInput',el('span','cite',String(i+1)),el('div','',strong(k),hint(text)),inputs[i])));
  if(data.hint)form.append(el('div','studyPlan',strong('本题已查看提示'),el('p','',data.hint)));
  const preview=async()=>{
    if(dialogBusy||busy||!current)return;
    const values={bounds:inputs[0].value,factor:inputs[1].value,total:inputs[2].value,question_id:t.id};
    const version=d.version;
    try{
      dialogBusy=true;showBusy(true);
      const r=await api('/demo',{track:6,mode:state.mode,action:'inspect_steps',question:'按步骤复盘',version,...values});
      if(version!==current?.version||r.version!==version)throw Error('资料已经改变，请重新读题。');
      const check=r.diagnostic.feedback;
      const body=[el('p','quote',check.message)];
      for(const [i,c] of check.checks.entries()){
        body.push(el('div','spread',strong((i+1)+'　'+c.label),el('span','badge'+(c.ok?'':' passive'),c.ok?'数值吻合':'请核对')));
      }
      let choice;
      if(!check.ok){
        choice=select('确认卡点',data.choices,check.suggestion);
        body.push(field('哪一步最符合你的实际情况？',choice),hint('这是根据三个数值给出的初步判断。你可以改选，也可以直接返回。'));
      }
      const thought=select('当时怎么想的',['跳过',...data.thoughts],'跳过');
      body.push(field('当时怎么想的（自选）',thought));
      body.push(hint('确认后记录结果、卡点、日期和题型编号，选择的思路可在月历回看。你填写的数值不写入错题本。'));
      popup(check.ok?'三步核对完成':'这一步与你的思路一致吗？',body,[
        btn('不记录，继续修改',closePanel,'quiet'),
        btn('确认复盘结果',()=>load('save_steps',{...values,consent:true,cause:choice?.value||'',thought:thought.selectedIndex?thought.value:''}),'primary')]);
    }catch(e){reportError(e);}finally{dialogBusy=false;showBusy(false);}
  };
  const tools=row(btn('核对三步',preview,'primary','tick'));
  inputs.forEach((f,i)=>onEnter(f,()=>i===2?preview():inputs[i+1].focus()));
  if(!data.hint){
    tools.append(btn('取一条提示',()=>ask('看看这一步的提示？','本机会记录本题用过提示，答对后单列为辅助练习。','记录并查看',async()=>{
      const values=inputs.map(f=>f.value);
      await load('step_hint',{question_id:t.id,consent:true});
      if(current?.diagnostic?.task?.id===t.id)document.querySelectorAll('.stepInput input').forEach((f,i)=>f.value=values[i]);
    }),'outline','star'));
  }
  form.append(tools,hint('核对本身不保存答案。这里检查三个关键数值，无法判定未写出的推导。'));
  target.append(form,panel);
}

// Voluntary and transient. No participant count, identity or inferred quote is ever recorded.
let consultation=null;
function trialNotes(){
  if(!consultation){
    popup('自愿试用 · 约 15 分钟',[
      strong('先取得试用者同意'),
      el('p','','用一组虚构题目，观察哪一步不清楚。本人可以随时停止。试用计时和选项只留在本页，刷新即清除，不会发送给任何人。'),
      hint('① 在分步复盘中故意填错端点。② 看系统能否指出最早的差异。③ 把卡点改成自己的判断，或不保存。④ 在记忆管理中找到并撤回。'),
      hint('练习中主动确认的复盘结果仍按本机存档规则保存。请使用临时存档，结束时关闭服务。')],
      [btn('先不参加',closePanel,'quiet'),btn('我同意开始试用',()=>{consultation=Date.now();closePanel();visit(6,'按步骤复盘');},'primary')]);
    return;
  }
  const ratings=['能否看出为什么推荐这道题','能否纠正判断','能否找到撤回入口'].map(k=>[k,select(k,['尚未回答','独自完成','需要帮助','未完成','未尝试'],'尚未回答')]);
  const obstacle=select('优先改进',['尚未回答','题意','提示','卡点说明','保存和撤回','暂无建议','其他'],'尚未回答');
  const exportNotes=()=>{
    if(ratings.some(([k,f])=>f.value==='尚未回答')||obstacle.value==='尚未回答'){
      $('panelError').textContent='请完成选择，没做的项目可选「未尝试」。';return;
    }
    const sample={scope:'自愿试用者手动选择。时长为页面计时，不能证明访谈或学习效果。未核实身份。',minutes:Math.floor((Date.now()-consultation)/60000),
      ratings:Object.fromEntries(ratings.map(([k,f])=>[k,f.value])),priority:obstacle.value};
    saveFile('洄声-单次试用自述.json',JSON.stringify(sample,null,2),'application/json');
    consultation=null;closePanel();
  };
  popup('这次使用感觉如何？',[hint('已打开约 '+Math.floor((Date.now()-consultation)/60000)+' 分钟。由试用者自行填写，不采集姓名、答案或任何引文。'),
    ...ratings.map(([k,f])=>field(k,f)),field('优先改进哪里？',obstacle),hint('仅下载本机文件。关闭表单不保留已选选项。')],
    [btn('停止并清除',()=>{consultation=null;closePanel();},'quiet'),btn('继续体验',closePanel,'outline'),btn('下载自述',exportNotes,'primary')]);
}

function practiceOrder(d,t){
  const file=el('input');
  file.type='file';file.accept='.json,application/json';file.setAttribute('aria-label','已授权的本机汇总');
  const results=el('div','orderResults');
  results.setAttribute('aria-live','polite');
  let run=0;
  const compare=async(choice)=>{
    const serial=++run;
    results.replaceChildren();
    $('panelError').textContent='';
    try{
      const extra={};
      if(choice==='aggregate'){
        const f=file.files?.[0];
        if(!f||f.size>20000)throw Error('请选择 20 KB 以内的同题组统计文件。');
        const raw=await f.text();
        // Reject individual sheets and unrecognized fields before contacting even the local server.
        let a;
        try{a=JSON.parse(raw);}catch(e){throw Error('文件格式有误，请选同题组的 JSON 汇总。');}
        if(!a||Object.keys(a).sort().join()!=='bank,both,mistakes,size,synthetic'||
           typeof a.synthetic!=='boolean'||typeof a.bank!=='string'||!/^[a-f0-9]{64}$/.test(a.bank)||
           !Number.isSafeInteger(a.size)||a.size<50||!Array.isArray(a.mistakes)||a.mistakes.length!==24||
           !a.mistakes.every(Number.isSafeInteger)||!Array.isArray(a.both)||a.both.length!==24||
           !a.both.every(r=>Array.isArray(r)&&r.length===24&&r.every(Number.isSafeInteger)))
          throw Error('仅支持同题组的题目统计。请勿导入含姓名或单份答卷的文件。');
        extra.value=JSON.stringify(a);
      }
      if(!results.isConnected||!$('panel').open||serial!==run)return;
      const data=await api('/demo',{track:6,mode:'local',question:d.question,action:'frac_rank',
                         version:d.version,question_id:t.id,choice,...extra});
      if(!results.isConnected||!$('panel').open||serial!==run||current?.version!==d.version)return;
      const title=(data.synthetic?'模拟汇总':'导入汇总 · 来源未核实')+'　'+data.used+' 道个人记录';
      results.append(strong(title),hint('优先值越高越建议先练。数值用于比较，不代表正确率、能力或学习效果。'),hint(data.used?'比较只看汇总、再加入你近期的独立记录。每题排除自身，重复只取最近一次。':'暂时只有汇总。还没有可用于调整的独立作答。'));
      for(const o of data.options){
        const label=o.label+'　'+o.exercise;
        results.append(box(strong(label),row(hint('优先值　'+o.base+' → '+o.priority+'　'+(o.shift>0?'+':'')+o.shift),
          btn('选择'+o.label,()=>ask('换成 '+o.exercise+'？','只保存题号、步骤和日期。未提交的输入会清空，不记错。','确认换题并记录',
            ()=>load('frac_pick',{question_id:t.id,consent:true,value:o.label})),'small'))));
      }
    }catch(e){if(results.isConnected&&serial===run)reportError(e);}
  };
  popup('对照选题依据',[hint('原推荐只参考你自己的记录。可临时对照相同 24 题的大组汇总，自行决定是否换题。'),
    row(btn('使用模拟汇总',()=>compare('example'),'primary')),
    el('details','tip',el('summary','','使用已授权的同题组汇总'),
      hint('仅限本机。至少 50 份完整答卷的题目统计，不含个人资料。仅本次计算，不写入档案。'),
      field('选择汇总 JSON',file),btn('读取并比较',()=>compare('aggregate'),'small')),results],
    [btn('保留原题',closePanel,'quiet')]);
}

function fractionReturn(d,r){
  const done=r.status==='已回看',now=r.status==='到期';
  const card=box(el('div','spread',el('h3','','隔日回看 · '+r.cause),el('span','badge passive',r.status)));
  const book=()=>{
    const gap=select('隔几天再看',['1 天','3 天','7 天','14 天'],r.suggestion+' 天');
    const parts=[hint('下一次会换一个问法，只回看自己选中的步骤。')];
    let reason=null;
    if(r.options){
      reason=select('那时是怎么想的',r.options,'只记这一步');
      parts.push(field('那时是怎么想的？可只记步骤',reason));
    }else parts.push(hint('沿用上次的记录 · '+r.reason));
    parts.push(field('从今天起隔几天再看',gap),hint('仅本机记录日期、步骤和所选标签。当日打开学习月历可见。不会主动发消息。确认后会清空未提交的输入。'));
    popup('预约一次回看',parts,[btn('先不约',closePanel,'quiet'),btn('记下预约',()=>load('frac_book',{
       question_id:r.id,consent:true,value:gap.value.split(' ')[0],reason:reason?.value||r.reason}),'primary')]);
  };
  if(now||done){
    card.append(el('p','quote',r.exercise));
    if(now){
      const f=input('隔日回看答案','',16,r.cause==='约成最简'?'最简分数':'一个整数');
      const submit=()=>ask('确认这次的首答？','只保存步骤、日期和结果，不保留输入。确认后才能看解释。','提交隔日首答',
            ()=>load('frac_return',{value:f.value,question_id:r.id,consent:true}));
      onEnter(f,submit);
      card.append(row(field('补上方框',f),btn('核对这一步',submit,'primary')));
    }else{
      card.append(strong(r.passed?'这次吻合':'再看这一步'),hint(r.solution),
        hint('当时的选择 · '+r.reason+'。可以在 '+r.suggestion+' 天后换个例子再试一次。'),btn('再约一次',book,'small'));
    }
  }else if(r.status==='等待'){
    card.append(hint('你记下了「'+r.reason+'」。'+r.due+' 再换个问法，继续练习不会覆盖这次预约。'));
  }else{
    card.append(hint('上次选了「'+r.cause+'」。隔几天换个问法，看看自己还记得吗？'),btn('预约隔日回看',book,'small','book'));
  }
  if(r.due){
    const origin=d.evidence.find(e=>e.ref===r.id);
    if(origin)card.append(btn('撤回这次预约',()=>eraseRecord(origin),'quiet'));
  }
  return card;
}

function fractionView(d){
  $('scene').textContent='分数阶梯 · 逐项核对';
  const data=d.fraction;
  $('actions').append(btn('回到错题本',()=>visit(6),'small','book'));
  if(!data){
    $('result').append(box(el('h2','',d.headline),el('p','',d.answer)));
    if(d.can_begin)$('result').append(btn('从分数减法开始',()=>ask('自己选择分数减法？','只保存选择的起点，不算一次错误。','记下这一起点',()=>load('frac_begin',{consent:true})),'primary'));
    return;
  }
  $('actions').append(btn('我的学习月历',()=>visit(6,'我的学习月历'),'small','book'));
  const t=data.task;
  if(data.delay)$('result').append(fractionReturn(d,data.delay));
  const card=box(el('div','spread',el('h2','','分数减法'),el('span','badge passive','留意 · '+data.focus)),
    hint(d.answer),el('div','integral',strong(t.exercise)),hint('任取一个公分母，按左右顺序写出两个新分子。最后写最简差值。'));
  const info=data.usable?'最近 24 次分数复盘中有 '+data.usable+' 次可作选题参考。提示、核对后完成和抄写失误不参与排序。':'还没有可用于排序的分数记录。建议题只是起点，不判断掌握程度。';
  const note=el('details','tip',el('summary','',icon('book'),'这道题怎么选的？'),hint(info),
    hint('按自己确认的卡点和以往步骤推荐，尽量避开最近三题。没有使用其他学习者的作答。'));
  if(data.picked){
    note.append(hint('本题由你选择。确认复盘后再恢复推荐。'));
    const origin=d.evidence.find(r=>r.kind==='分数自选');
    if(origin&&state.mode==='local')card.append(btn('撤回本题选择',()=>eraseRecord(origin),'small danger','trash'));
  }
  const options=row();
  if(data.options?.length){
    const pick=()=>{
      const labels=data.options.map(o=>o.label+'　'+o.exercise);
      const selectStep=select('这次想练的步骤',labels,labels[0]);
      popup('自己选这一题',[hint(info),field('这次想练的步骤',selectStep),
        hint('确认后只在本机记下选择、题号和日期，并替换本题。已填的草稿不会保留，不增加复盘或错误次数。'),
        hint('在取提示或核对出差异前可选一次。在本机 T5 的“事件”中撤回这次选择，相关后续记录也会移除。')],
        [btn('保留原题',closePanel,'quiet'),btn('确认换题并记录',()=>load('frac_pick',{
          question_id:t.id,consent:true,value:data.options[selectStep.selectedIndex].label}),'primary')]);
    };
    options.append(btn('自己选这一题',pick,'small','book'),hint(data.usable?'推荐仅供参考':'暂无独立作答依据'));
    if(state.mode==='local')options.append(btn('对照选题依据',()=>practiceOrder(d,t),'small'));
    card.append(options);
  }
  if(data.checked)card.append(hint('本题已经核对过差异。可以修改后再核对，或先确认这次复盘再换题。'));
  card.append(note);
  const labels=['公分母','左分子','右分子','最终差值'];
  const fields=['base','left','right','total'];
  const inputs=labels.map((x,i)=>{const f=input(x,'',16,i===3?'例 1/2':'整数');if(i<3)f.inputMode='numeric';return f;});
  card.append(el('div','fraction-grid',...inputs.map((f,i)=>field(labels[i],f))));
  const check=async()=>{
    if(busy||dialogBusy)return;
    const values=Object.fromEntries(fields.map((k,i)=>[k,inputs[i].value]));
    values.question_id=t.id;
    try{
      dialogBusy=true;showBusy(true);
      const out=await api('/demo',{track:6,mode:state.mode,question:d.question,action:'frac_check',version:d.version,...values});
      if(current?.version!==out.version)throw Error('资料已更新，请重新读题。');
      if(out.fraction.checked&&options.isConnected)options.replaceChildren(hint('本次已经核对出差异。可以修改后再核对，或先确认这次复盘再换题。'));
      const f=out.fraction.feedback,body=[el('p','quote',f.message)];
      f.checks.forEach((match,i)=>body.push(el('div','spread',strong(data.choices[i]),el('span','badge'+(match?'':' passive'),match?'吻合':'待核对'))));
      const cause=f.correct?null:select('分数卡点',data.choices,f.first);
      if(cause)body.push(field('最符合你思路的一步',cause));
      body.push(hint('保存后按这一步选下一题。只存题号、日期和自选结果，原始输入不保存。'));
      popup('逐项核对',body,[btn('暂不记录',closePanel,'quiet'),btn('确认分数复盘',()=>load('frac_save',{...values,cause:cause?.value||'',consent:true}),'primary')]);
    }catch(e){reportError(e);}finally{dialogBusy=false;showBusy(false);}
  };
  inputs.forEach((f,i)=>onEnter(f,()=>i===3?check():inputs[i+1].focus()));
  const actions=row(btn('核对分数',check,'primary','tick'));
  if(data.hint)card.append(el('div','studyPlan',data.hint));
  else actions.append(btn('分数提示',()=>ask('本题需要提示吗？','本机将记录这次提示，完成后单独统计。','查看并记录',async()=>{
    const values=inputs.map(f=>f.value);
    await load('frac_hint',{question_id:t.id,consent:true});
    if(current?.fraction?.task?.id===t.id)document.querySelectorAll('.fraction-grid input').forEach((f,i)=>f.value=values[i]);
  }),'outline'));
  card.append(actions);
  $('result').append(card);
  if(data.worked)$('result').append(box(el('h3','','上题的另一种核对方法'),...data.worked.map(t=>el('p','',t)),
    hint('本档确认 '+data.attempts+' 次，独立完成 '+data.independent+' 次，提示后完成 '+data.assisted+' 次，核对后完成 '+data.revised+' 次。')));
}

function monthView(d){
  $('scene').textContent='我的学习月历 · 近 30 天';
  const m=d.learning;
  $('actions').append(btn('回到错题本',()=>visit(6),'small','book'));
  const top=el('div','spread',el('h2','',d.headline),el('span','badge passive','最近 30 天'));
  const hero=box(top,el('p','quote',d.answer));
  $('result').append(hero);
  if(state.empty)return;
  if(m.next)hero.append(btn((m.due_now?'去复测 · ':'下一题 · ')+m.next,()=>visit(6,m.next),'primary','study'));
  if(m.fraction_due&&(!m.fraction_ready||m.next!=='分数阶梯'))
    hero.append(btn(m.fraction_ready?'分数回看已到期':'查看分数预约',()=>visit(6,'分数阶梯'),'small'));
  const grid=el('div','study-days'),info=el('p','hint','点击日期，分别看本人确认、虚构起点和模拟复测。');
  info.setAttribute('aria-live','polite');
  for(const day of '一二三四五六日')grid.append(el('span','weekday','周'+day));
  const offset=(new Date(m.calendar[0].date+'T12:00:00Z').getUTCDay()+6)%7;
  for(let j=0;j<offset;j++)grid.append(el('span','pad'));
  for(const r of m.calendar){
    const label=r.date+' · 本人确认 '+r.own+' 次 · 虚构起点 '+r.seed+' 条 · 模拟复测 '+r.simulated+' 次 · 变式 '+r.quiz+' 次'+(r.returns?' · 隔日回看 '+r.returns+' 次':'');
    const b=btn(r.date.slice(-2),()=>{
      grid.querySelectorAll('button').forEach(n=>n.setAttribute('aria-pressed',String(n===b)));
      info.textContent=label;
    },'activity'+(r.returns?' returned':r.own?' own':r.simulated?' simulation':r.seed?' seed':r.quiz?' tested':''));
    b.setAttribute('aria-label',label);b.title=label;b.setAttribute('aria-pressed','false');
    if(r===m.calendar.at(-1))b.setAttribute('aria-current','date');
    if(r.date.endsWith('-01'))b.firstChild.textContent=Number(r.date.slice(5,7))+'/1';
    if(r.own||r.simulated||r.seed||r.quiz||r.returns)b.append(el('span','',r.returns?'回':r.own?'练':r.simulated?'演':r.seed?'例':'测'));
    grid.append(b);
  }
  const stats=el('div','stepStats');
  for(const [k,n] of [['独立完成',m.independent],['提示后完成',m.assisted],['核对后完成',m.revised],['再练一步',m.retry]])
    stats.append(el('div','',strong(String(n)),hint(k)));
  const card=box(el('h3','',m.calendar[0].date+' 至 '+m.calendar.at(-1).date),hint('练 · 本人确认 '+m.own+' 次　例 · 虚构起点 '+m.seed+' 条　演 · 模拟复测 '+m.simulated+' 次'),
    grid,info,stats,hint('本人统计仅含确认的分步和分数复盘，按本机实际日期记录。本场曾核对出差异再改对时单列，关闭程序后未保存的核对状态会清除。'));
  for(const [label,items] of [['我选过的思路',m.strategies],['最近反复练习的步骤',m.hot]]){
    if(items.length)card.append(strong(label),row(...items.map(t=>el('span','badge passive',t.label+' × '+t.count))));
  }
  if(m.returns?.length){
    const n=m.returns.length;
    const history=el('details','tip returnHistory',el('summary','',icon('book'),'回 · 隔日首答 '+n+' 次，核对实际间隔'));
    history.append(hint('回看单独计数。一次吻合只描述当时这道题，不代表长期掌握。下列内容仅在本机显示，不进入分享统计。'));
    for(const r of m.returns){
      const actions=row();
      for(const [ref,label] of [[r.booking,'预约记录'],[r.ref,'首答记录']]){
        const i=d.evidence.findIndex(v=>v.ref===ref);
        if(i>=0)actions.append(btn(label+' '+(i+1),()=>locate(i),'small','link'));
      }
      history.append(el('section','pastRecord',strong(r.date+' · '+r.cause),
        el('p','', '约好隔 '+r.planned+' 天，实际隔 '+r.days+' 天。'+(r.passed?'这次吻合。':'再看看这一步。')),actions));
    }
    card.append(history);
  }
  if(m.quiz[1])card.append(hint('测 · 变式首答吻合 '+m.quiz[0]+' / '+m.quiz[1]+' 次。单题结果不代表长期掌握，不计入对外统计。'));
  if(m.own&&state.mode==='local'){
    const share=async()=>{
      try{
        const out=await api('/demo',{action:'share_learning',track:6,question:d.question,version:d.version,consent:true,mode:'local'});
        if(out.version!==current?.version)throw Error('资料已变更，请重新核对。');
        const r=out.summary;
        saveFile('洄声-复盘次数.txt','最近三十天的复盘次数\n本人确认 '+r.confirmed+'\n独立完成 '+r.independent+'\n提示后完成 '+r.assisted+'\n核对后完成 '+r.revised+'\n再练一步 '+r.retry);
        closePanel();
      }catch(e){reportError(e);}
    };
    card.append(btn('预览可分享的统计',()=>popup('自己决定是否分享',[strong('确认 '+m.own+' 次'),
      el('p','', '独立 '+m.independent+'　提示后 '+m.assisted+'　核对后 '+m.revised+'　再练 '+m.retry),
      hint('只下载五项总数，没有姓名、日期、卡点、原文或编号。不会自动转发。导出后无法远程收回。')],
      [btn('留给自己',closePanel,'quiet'),btn('只导出次数',share,'primary')]),'outline compact','arrow'));
  }
  $('result').append(card);
}

function quizView(d){
  $('scene').textContent='变式自测 · 保留首答';
  const t=d.quiz;
  $('actions').append(row(btn('回到分步复盘',()=>visit(6,'按步骤复盘'),'small','study'),btn('我的学习月历',()=>visit(6,'我的学习月历'),'small','book')));
  const card=box(el('div','eyebrow','变式自测　/　每份复盘一次'),el('h2','',d.headline),el('p','quote',t?t.exercise:d.answer));
  $('result').append(card);
  if(!t)return;
  if(t.done){
    card.append(el('div','studyPlan',strong(t.passed?'这次吻合':'可以再试试这一类题'),el('p','',t.solution)),
      hint('这次首答已单独记录。实际解题过程和长期掌握情况仍由你自己判断。'));
  }else{
    const f=input('自测答案','',25,t.skill==='端点代换'?'起点, 终点':'整数或分数');
    const send=()=>ask('提交本次自测？','提交后显示参考思路。只保存步骤标签和首答结果，不能用另一次答题覆盖。输入格式不计错。','提交并看参考',()=>load('submit_quiz',{question_id:t.id,value:f.value,consent:true}));
    card.append(field(t.skill==='端点代换'?'两个端点，用逗号分开':'精确数值',f),row(btn('确认自测答案',send,'primary','tick')),
      hint('选自上次确认的卡点。先独立试一次，没有提示。'));
    onEnter(f,send);
  }
}
