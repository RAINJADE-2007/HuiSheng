'use strict';
// All SVG paths and labels here are application-owned constants. Never interpolate user content.
const pathIcons = {
 water:'M2 7c4 4 6-4 10 0s6-4 10 0M2 12c4 4 6-4 10 0s6-4 10 0M2 17c4 4 6-4 10 0s6-4 10 0',
 chat:'M21 11.5a9 8.5 0 0 1-9 8.5 10 10 0 0 1-4.3-1L3 21l1.4-4.8A8 8 0 0 1 3 11.5 9 8.5 0 0 1 21 11.5ZM8 10h8m-8 4h5',
 book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1Zm0 0v14M5 9h4m-4 4h3',
 team:'M10 4a3.5 3.5 0 1 0 0 7 3.5 3.5 0 1 0 0-7ZM3 20v-1a6 5 0 0 1 6-5h2a6 5 0 0 1 6 5v1m-1-16q6 3 0 7m3 3q4 2 3 6',
 sliders:'M3 6h5m4 0h9M3 12h11m4 0h3M3 18h3m4 0h11M8 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0Zm6 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0Zm-8 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0Z',
 study:'M2 9l10-5 10 5-10 5ZM6 12v5q6 5 12 0v-5m4-3v8',
 relay:'M9 5a3 3 0 1 0 6 0 3 3 0 1 0-6 0ZM2 18a3 3 0 1 0 6 0 3 3 0 1 0-6 0Zm14 0a3 3 0 1 0 6 0 3 3 0 1 0-6 0ZM10.5 8 6 15m7.5-7L18 15M8 18h8',
 flask:'M8 3h8m-6 0v7l-6 9q-1 2 2 2h12q3 0 2-2l-6-9V3M7 15h10',
 refresh:'M3 11a9 9 0 1 1 2 7m-2-14v7h7',
 reload:'M3 11a9 9 0 1 1 2 7m-2-14v7h6m3-4v5l4 2',
 shield:'M12 2l8 4v6c0 4-4 8-8 10-4-2-8-6-8-10V6Zm-4 10 3 3 5-6',
 help:'M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20ZM9 9a3 3 0 1 1 4 3q-1 0-1 2m0 3h.01',
 right:'m9 5 7 7-7 7',down:'m5 9 7 7 7-7',close:'M6 6l12 12M6 18 18 6',plus:'M5 12h14M12 5v14',
 send:'M3 12h17m-7-7 7 7-7 7',tick:'m4 12 5 5L20 6',
 link:'M9 14l6-6m-2-3 1-1a5 5 0 1 1 7 7l-4 4a5 5 0 0 1-7 0m1 4-1 1a5 5 0 0 1-7-7l4-4a5 5 0 0 1 7 0',
 pen:'m15 5 4 4M4 20l4-1L21 6l-3-3L5 16Z',
 trash:'M3 6h18M9 6V3h6v3m-10 0 1 15h12l1-15M10 10v7m4-7v7',
 file:'M5 3h10l4 4v14H5ZM14 3v6h5M9 13h6m-6 4h4',
 arrow:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
 star:'M12 2Q11 11 3 12q8 1 9 10 1-9 9-10-8-1-9-10Z',
 search:'M17 10a7 7 0 1 0-14 0 7 7 0 1 0 14 0Zm-2 5 6 6',
 clock:'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Zm0 4v5l3 2',
};
function icon(name){
  const n=document.createElementNS('http://www.w3.org/2000/svg','svg');
  for(const [key,val] of Object.entries({width:18,height:18,viewBox:'0 0 24 24',fill:'none',stroke:'currentColor','stroke-linecap':'round','stroke-linejoin':'round','stroke-width':1.8,'aria-hidden':'true'}))n.setAttribute(key,val);
  const p=document.createElementNS(n.namespaceURI,'path');
  p.setAttribute('d',pathIcons[name]||pathIcons.star);n.append(p);return n;
}
const tracks = [
 ['NPC 记得你','一盏灯，两条航线','在同一座港口兑现或错过约定，看看下一次相遇会发生什么。','第四章 · 再次靠岸','water'],
 ['越用越懂你','同一句话，三次相遇','用同一个问题，看看洄声如何跟上你的目标和习惯。','向洄声提问','chat'],
 ['我的第二大脑','决定背后的线索','找回散落在日记、群聊和纪要里的决定。追问时可以沿用上次的项目。','检索与追问','book'],
 ['我们记得','把决定交给下一届','谁提出方案，为什么做这个决定，哪些事还没办完？','社团交接 · 迎新日','team'],
 ['遗忘的艺术','下一次回答，由你决定','查看每条记忆的用途。更正或撤回后，重开数据库，用同一句话核对。','管理我的记忆','sliders'],
 ['记忆向善','从卡住的那一步开始','记下做题时的思路。洄声会优先挑出最近反复出错的步骤。','我的错题本 · 近 30 天','study'],
 ['Agent 记忆网络','接力时，带走什么？','只交接共享结论、未决事项和来源编号。把个人草稿留在原处。','调研 → 产品 → 写作','relay']
];
function paintScene(track,branch){
  const light=track!==1||branch==='sail'||branch==='watch';
  const sky=['#176477','#155d68','#30567c','#216456','#435079','#2f655f','#364978'][track-1];
  const moon=track===1&&!light?'#97c0c8':'#ffdb98';
  const stars=Array.from({length:36},(_,i)=>'<circle cx="'+(65+i*97%463)+'" cy="'+(5+i*i*7%95)+'" r="'+(i%5===0?1.45:0.8)+'" opacity="'+(0.3+i%7*.09)+'"/>').join('');
  const ripples=Array.from({length:14},(_,i)=>'<path d="M'+(134+i*71%380)+' '+(149+i*13%30)+'h'+(9+i%5*7)+'" opacity="'+(.13+i%3*.08)+'"/>').join('');
  const glints=Array.from({length:9},(_,i)=>'<path d="M'+(340+(i*11)%23)+' '+(135+i*5)+'h'+(41-3*i)+'" opacity="'+(.62-i*.043)+'"/>').join('');
  const beam=light?'<path d="M462 75 259 39 244 81 461 81" fill="url(#beam)"/>':'';
  const art='<svg viewBox="0 0 560 184" preserveAspectRatio="xMaxYMax meet" xmlns="http://www.w3.org/2000/svg" fill="none">'+
    '<defs><linearGradient id="bay" x1="0" y1="0" x2=".89" y2=".75"><stop stop-color="#103946"/><stop offset=".45" stop-color="'+sky+'"/><stop offset="1" stop-color="#70adab"/></linearGradient>'+
    '<linearGradient id="fade"><stop stop-color="#103946"/><stop offset=".43" stop-color="#103946" stop-opacity="0"/></linearGradient>'+
    '<linearGradient id="ocean" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#71c1b5"/><stop offset="1" stop-color="#156377"/></linearGradient>'+
    '<linearGradient id="beam"><stop stop-color="#fff5bd" stop-opacity="0"/><stop offset="1" stop-color="#fff5bd" stop-opacity=".72"/></linearGradient>'+
    '<linearGradient id="whaleBody" x1="0.2" y1="0" x2=".6" y2="1"><stop stop-color="#55bcb6"/><stop offset=".35" stop-color="#21868b"/><stop offset="1" stop-color="#0c485c"/></linearGradient></defs>'+
    '<path fill="url(#bay)" d="M0 0h560v184H0Z"/><g fill="#f8f1d3">'+stars+'</g>'+
    '<circle cx="366" cy="89" r="68" fill="'+moon+'" opacity=".08"/><circle cx="366" cy="89" r="56" stroke="'+moon+'" opacity=".32"/><circle cx="366" cy="89" r="47" fill="'+moon+'"/>'+
    '<g fill="#f9edd1" opacity=".48"><path d="M394 65q5-6 20-6 11-12 24 0 21 1 23 6Z"/><path d="M277 88q9-6 27-4 14-12 24 0 10-1 19 4Z"/></g>'+
    '<path fill="#45828b" d="M191 127q16-9 42-9l26-13 15 2 37-15 25 17 18 1 19 11 42-12 27-19 26 17 45-17 13 3 34-12v60H192Z"/>'+
    '<path fill="#225e70" d="M219 131l42-14 41 1 26-4 40 13 34-6 58-16 31 6 42-12 27-2v46H211Z"/>'+
    '<path fill="url(#ocean)" d="M0 129h560v55H0Z"/><g stroke="#eef8d1" stroke-width="1.5" stroke-linecap="round">'+glints+ripples+'</g>'+
    '<path fill="#0e404d" d="M397 138q19-8 29-7l20-12 13 1 24-7 14 4 20-8 43 7v31Z"/>'+
    '<path fill="#213c4e" d="M454 123l7-39h14l7 38Z"/><path fill="#f9eed1" d="M454 123l7-39h10l4 38Z"/>'+
    '<path fill="#d76d50" d="M457 108l17-5-1-10-14 5Z"/><path d="M456 83h22v4h-22Z" fill="#0b3544"/>'+
    '<path d="M461 72h13v10h-13Z" stroke="#0e3848" stroke-width="2" fill="'+(light?'#ffe099':'#355562')+'"/>'+
    '<path d="m457 72 11-8 11 8Zm11-7v-4" stroke="#17394b" fill="#ca6b4c"/>'+beam+
    (branch==='watch'?'<g stroke="#ffe19d" stroke-width="1.5"><path d="M300 25l20 9 15-10 19 5 9-9 17 6 2-11-19 5"/><path fill="#fff1bb" d="M300 16l2 7 7 2-7 2-2 7-2-7-7-2 7-2Z"/></g>':'')+
    '<path fill="#e8d7ad" d="M488 111h22v9h-22Z"/><path fill="#183e4a" d="M484 112l9-8h15l6 8Z"/><path fill="#ffd770" d="M490 114h3v3h-3Zm8 0h3v3h-3Z"/>'+
    '<path d="M495 153q30-11 65-7v38H346Q420 180 495 153Z" fill="#103e52" opacity=".8"/>'+
    '<path d="M300 40q5-5 11 0 4-8 11-6M264 46q4-3 8 1 2-6 9-6" stroke="#caece1" stroke-width="1.6" stroke-linecap="round"/>'+
    '<g class="whale"><path d="M117 117C144 55 211 56 257 100Q304 145 334 100Q308 103 300 76Q330 69 344 93Q355 70 380 76Q374 100 352 105Q328 176 222 167Q140 165 117 117Z" fill="url(#whaleBody)" stroke="#85d9c7" stroke-width="1.5"/>'+
    '<path d="M118 118Q150 149 224 129Q245 123 283 138Q206 199 118 118Z" fill="#caeae0"/>'+
    '<path d="M143 133Q160 150 188 156M169 135Q189 151 211 154M196 134Q217 148 236 147" stroke="#75b2af" stroke-width="1.3"/>'+
    '<path d="M221 114q26 0 52 17-6 23-35 25 5-23-17-42" fill="#15556b"/><path d="M219 114q29-1 54 17" stroke="#57a2a5"/>'+
    '<circle cx="173" cy="106" r="5.5" fill="#062f3e"/><circle cx="175" cy="104" r="1.9" fill="white"/><ellipse cx="191" cy="116" rx="7" ry="3.5" fill="#f0aa91"/>'+
    '<path d="M137 118Q156 132 185 118" stroke="#0c4756" stroke-width="2.4" stroke-linecap="round"/>'+
    '<path d="M188 53q-12-20-27-9m36 4q3-21 23-18m-30 8-5-12" stroke="#9adcd5" stroke-width="4" stroke-linecap="round"/>'+
    '<g fill="#cbf6e8"><circle cx="155" cy="51" r="2.5"/><circle cx="225" cy="34" r="2"/><circle cx="207" cy="85" r="2"/><circle cx="217" cy="90" r="2.8"/><circle cx="227" cy="94" r="1.5"/></g></g>'+
    '<path d="M4 159Q92 136 157 154T291 155Q335 136 389 165L560 184H0Z" fill="#125068"/>'+
    '<path fill="#0e3548" d="M0 147Q95 148 156 166T318 167Q444 145 560 178V184H0Z"/>'+
    '<path d="M114 148q24-1 41 6m21 6 16 4m64-1q24-3 48-12m34 8q18-5 42-3" stroke="#9cddcb" stroke-linecap="round" stroke-width="2"/>'+
    '<path fill="url(#fade)" d="M0 0h560v184H0Z"/></svg>';
  document.getElementById('sceneArt').innerHTML=art;
}
