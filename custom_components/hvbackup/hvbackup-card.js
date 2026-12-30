// HvBackup 1.27 · MQTT
const tag='hvbackup-monitor';
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
const list=x=>Array.isArray(x)?x:[];
const states={idle:'Ожидание',running:'Копирование',queued:'В очереди',loading:'Обновление',restoring:'Восстановление',error:'Ошибка хоста'};
const week=['Вс','Пн','Вт','Ср','Чт','Пт','Сб'];
function describeRule(v){
 if(v.auto===false||v.rule?.mode==='off')return 'Автокопирование выключено';
 const r=v.rule;
 if(!v.auto||!r?.mode)return 'Режим неизвестен';
 if(r.mode==='interval')return 'Интервал · '+r.minutes+' мин';
 const times=[r.time,r.second].filter(Boolean).join(' и ');
 if(r.mode==='daily')return 'Ежедневно · '+times;
 const days=String(r.days??'').split(',');
 const chosen=[1,2,3,4,5,6,0].filter(d=>days.includes(String(d))).map(d=>week[d]).join(', ');
 return r.mode==='weekly'&&chosen?'По дням недели · '+chosen+' в '+times:'Режим неизвестен';
}
const paths={disk:'Диск',nas:'NAS',ftp:'FTP'};
const css=`
:host{display:block;--ink:#132f43;--mut:#577181;--bg:#fff;--tile:#eef5f6;--line:#dbe8ea;--teal:#077767;--amber:#92520a;--cream:#fff2d9;--bad:#b33340;--rose:#ffe7e7}
:host(.night){--ink:#edf6fc;--mut:#b4cbd6;--bg:#192e3d;--tile:#253e4c;--line:#375364;--teal:#6cdbbe;--amber:#ffd194;--cream:#493720;--bad:#ff9893;--rose:#492732}
*{box-sizing:border-box}ha-card{display:block;overflow:hidden;background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:23px;font:500 14px/1.4 "Segoe UI",Roboto,sans-serif;font-variant-numeric:tabular-nums;box-shadow:0 6px 24px #143e5610;container-type:inline-size}
header{background:radial-gradient(ellipse at 98% 30%,#176367 0,transparent 65%),#102e43;color:white;padding:20px 20px 18px}
.flex,summary{display:flex;align-items:center;gap:10px}.apart{justify-content:space-between}
.pill{white-space:nowrap;background:#ffffff14;color:#a1f6d5;border-radius:24px;padding:5px 10px;font-size:12px;font-weight:600}.pill:before{content:'●';margin-right:6px}.off{color:#ffd397}
h2{font:650 22px/1.2 "Segoe UI",sans-serif;letter-spacing:-.7px;margin:0 0 4px}header small{color:#c5dfe7}small{display:block;color:var(--mut);font-size:12px;font-weight:500}svg{flex:none}header .hero{margin-top:0;gap:10px}
section{padding:16px 18px 8px}.stats{display:grid;grid-template-columns:1fr 1fr;gap:9px}.stats div{border-radius:14px;padding:12px;background:var(--tile);min-width:0}.stats b{display:block;font-size:17px;letter-spacing:-.4px;margin:3px 0;overflow-wrap:anywhere}
.alert{padding:10px 12px;margin:0 0 12px;border-radius:12px;background:var(--cream);color:var(--amber);font-size:13px;overflow-wrap:anywhere}.error{background:var(--rose);color:var(--bad)}
h3{font-size:11px;text-transform:uppercase;letter-spacing:1.2px;margin:18px 0 5px;color:var(--mut)}
summary{cursor:pointer;list-style:none;min-height:61px;padding:9px 0}summary::-webkit-details-marker{display:none}details+details,footer{border-top:1px solid var(--line)}.name{flex:1;min-width:0;overflow-wrap:anywhere}.machine{background:var(--tile);padding:8px;border-radius:11px;color:var(--mut)}.ok{color:var(--teal)}.bad{color:var(--bad)}.right{text-align:right;font-size:13px}.chev{color:var(--mut)}details[open] .chev{transform:rotate(180deg)}
.detail{padding:12px;background:var(--tile);border-radius:12px;margin:0 0 10px;font-size:13px;line-height:1.8;overflow-wrap:anywhere}
footer{padding:11px 18px;color:var(--mut);font-size:11px;flex-wrap:wrap}footer a{color:var(--teal);font-size:13px;text-underline-offset:3px;padding:5px 0}progress{width:100%;accent-color:#10c6ad;height:8px}
.manage{border-top:1px solid var(--line)}
.manage>summary{padding:12px 18px;min-height:48px;color:var(--teal);font-weight:650;justify-content:space-between}
.manage>summary:hover{background:var(--tile)}
.manage>summary:focus-visible{outline:2px solid var(--teal);outline-offset:-3px}
.manage>summary svg{transition:transform .18s ease}
.manage[open]>summary svg{transform:rotate(180deg)}
.manage-body{padding:4px 18px 16px}
#server{width:100%;margin-bottom:10px}
.pick{font-weight:650;margin-bottom:10px}.buttons{display:grid;grid-template-columns:1fr 1fr;gap:8px}
button,input,select{font:600 13px "Segoe UI",sans-serif;background:var(--tile);border:0;border-radius:11px;color:var(--ink);padding:10px 7px;cursor:pointer;min-width:0;min-height:40px}
select,input{flex:1}button:disabled,input:disabled,select:disabled{opacity:.5;cursor:default}#now,#save{background:#087667;color:white}
#pending,#schedule,[role=status]:not(:empty){margin-top:10px}#pending{color:var(--teal);overflow-wrap:anywhere}#cancel,#stop,#unqueue{color:var(--bad);background:var(--rose)}
#later,#unqueue{width:100%;margin-top:8px}#speed{max-width:94px;text-align:center;cursor:text}#apply{color:var(--teal)}
.rate{margin-top:11px;font-size:13px;justify-content:space-between}.rate label{flex:1}.controls small{color:var(--mut);margin-top:5px}.controls [hidden]{display:none}
#refresh,#rule,#mode,#schedule input,#schedule button{width:100%}
#refresh{color:var(--teal);margin:0 0 12px}
.recurring{margin-top:16px;padding:14px 0 6px;border-top:1px solid var(--line)}
.recurring fieldset{border:0;padding:0;margin:10px 0 0;min-width:0}
.recurring button#reset{color:var(--teal);padding:3px 8px;min-height:28px;font-size:12px}
.recurring .flex{font-size:13px}.recurring b{font-size:15px}
#first,#second,#interval input{max-width:115px;text-align:center}
#times>.flex,#interval,#week,#rule,#schedule button{margin-top:8px}
#twice{min-height:auto;accent-color:var(--teal);width:17px;height:17px;margin:0}
#week:not([hidden]){display:grid;grid-template-columns:repeat(7,1fr);gap:4px}
#week label{position:relative}
#week input{position:absolute;inset:0;opacity:0;width:100%;margin:0;min-height:0}
#week span{display:grid;place-items:center;height:38px;font-size:13px;background:var(--tile);border-radius:9px}
#week input:checked+span,#rule{background:#087667;color:#fff}
#week input:focus-visible+span{outline:2px solid var(--teal);outline-offset:1px}
#fields:disabled #week{opacity:.55}
#nextRun,[role=status],.controls #activeRule,.rule-line{color:var(--teal)}
.rule-line,.controls #activeRule{font-weight:650;line-height:1.5;overflow-wrap:anywhere}
.controls #intervalHelp{padding:6px 9px;background:var(--tile);border-radius:8px}
.controls input,.controls select{max-width:100%}
#schedule input{box-sizing:border-box;display:block}
:host(.night) input{color-scheme:dark}
@container(max-width:355px){header,section,.manage>summary{padding:13px}.manage-body{padding:0 13px 13px}section{padding-bottom:4px}.stats b{font-size:14px}.stats div{padding:9px}.machine{display:none}h2{font-size:22px}header svg{display:none}.flex,summary{gap:6px}#speed{max-width:76px}.rate label{font-size:12px}}
`;
class HvBackupMonitor extends HTMLElement{
 initControl(){
 const p=this.shadowRoot.querySelector('.controls');
 p.innerHTML=`<button id="refresh">↻ Обновить список ВМ</button>
 <div class="flex pick"><label for="vm">Машина</label><select id="vm" aria-label="Выбор ВМ"></select></div>
 <div class="buttons"><button id="now">▷ Запустить сейчас</button><button id="stop">■ Остановить</button></div>
 <button id="unqueue" hidden>Убрать из очереди</button>
 <div class="flex rate"><label for="speed">Лимит, МБ/с</label><input id="speed" type="number" required min="0" max="100000" step="1" inputmode="numeric" placeholder="—"><button id="apply">Применить</button></div>
 <small id="hint"></small>
 <div class="recurring">
 <div class="flex apart"><b>Расписание ВМ</b><button id="reset" hidden>Сбросить</button></div>
 <small id="activeRule"></small>
 <small id="ruleHint"></small>
 <fieldset id="fields">
 <select id="mode" aria-label="Периодичность">
 <option value="off">Автокопирование выключено</option>
 <option value="daily">Ежедневно</option>
 <option value="weekly">По дням недели</option>
 <option value="interval">Через интервал</option>
 </select>
 <div id="week" role="group" aria-label="Дни недели">${[1,2,3,4,5,6,0].map(d=>'<label><input type="checkbox" value="'+d+'"><span>'+week[d]+'</span></label>').join('')}</div>
 <label id="interval" class="flex">Каждые <input type="number" min="1" max="43200" required step="1" inputmode="numeric" aria-label="Интервал в минутах"> мин.</label>
 <small id="intervalHelp">После сохранения интервал заменит график по дням и часам. 60 минут — один запуск в час.</small>
 <div id="times">
 <div class="flex apart"><label for="first">Время запуска</label><input id="first" type="time" step="60" required></div>
 <div class="flex apart"><label class="flex" for="twice"><input type="checkbox" id="twice">Второй запуск</label><input id="second" aria-label="Второе время" type="time" step="60" required></div>
 </div>
 <button id="rule">Сохранить расписание</button>
 </fieldset>
 <small id="nextRun"></small>
 </div>
 <button id="later">Разовый запуск по дате</button>
 <div hidden id="schedule"><input type="datetime-local" aria-label="Дата и время разового запуска" step="60" required><button id="save">Назначить</button><small>Один раз · местное время устройства</small></div>
 <div id="pending" hidden><div class="flex apart"><b></b><button id="cancel">Отменить</button></div></div><small role="status"></small>`;
 const q=s=>p.querySelector(s);this.q=q;
 const status=s=>q('[role=status]').textContent=s;
 const when=at=>new Date(at*1000).toLocaleString('ru-RU',{day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit'});
 const clock=q('#schedule input');
 q('#vm').onchange=()=>{q('#schedule').hidden=true;status('');this.updateControl()};
 q('#speed').oninput=()=>{this.edited=true;this.updateControl()};
 q('#fields').oninput=()=>{this.ruleEdited=true;status('');this.updateControl()};
 q('#reset').onclick=()=>{this.ruleEdited=false;this.ruleSource=null;status('');this.updateControl()};
 q('#later').onclick=()=>{
   q('#schedule').hidden=!q('#schedule').hidden;
   const d=new Date(this.plan?this.plan.at*1000:Date.now()+3600000);
   clock.value=new Date(+d-d.getTimezoneOffset()*60000).toISOString().slice(0,16);
 };
 const send=async mode=>{
 if(this.busy||q('#'+mode).disabled)return;
 const vm=q('#vm').value;
 const action={now:'start',stop:'stop',unqueue:'dequeue',save:'schedule',cancel:'cancel',apply:'speed'}[mode];
 let data={entity_id:this.selected,vm,action},service='backup';
 let question='';
 if(mode==='refresh'){
   service='refresh_vms';data={entity_id:this.selected};
 }else if(mode==='rule'){
   const kind=q('#mode').value;
   service='set_schedule';data={entity_id:this.selected,vm,mode:kind};
   if(kind==='interval'){
     const interval=q('#interval input');if(!interval.reportValidity())return;
     data.minutes=interval.valueAsNumber;
   }else if(kind!=='off'){
     if(kind==='weekly'){
       data.days=[...p.querySelectorAll('#week input:checked')].map(i=>i.value);
       if(!data.days.length)return status('Выберите хотя бы один день недели.');
     }
     if(!q('#first').reportValidity())return;
     data.time=q('#first').value;
     if(q('#twice').checked){
       if(!q('#second').reportValidity())return;
       data.second=q('#second').value;
       if(data.second===data.time)return status('Укажите два разных времени.');
     }
   }else question='Выключить автокопирование «'+vm+'»? Разовый запуск сохранится.';
 }else if(mode==='now')question='Запустить внеочередной бэкап '+vm+' сейчас?';
 else if(mode==='save'){
   if(!clock.reportValidity())return;
   const d=new Date(clock.value);
   if(!Number.isFinite(+d)||+d<=Date.now()||+d>=Date.now()+366*86400000)return status('Выберите будущую дату в пределах года.');
   if(new Date(+d-d.getTimezoneOffset()*60000).toISOString().slice(0,16)!==clock.value)return status('Такого местного времени нет. Выберите другое время.');
   data.at=+d/1000;question='Создать копию '+vm+' один раз '+when(data.at)+'?';
 }else if(mode==='cancel')question='Отменить разовый запуск для '+vm+'?';
 else if(mode==='stop'||mode==='unqueue'){
   data.job_id=(mode==='stop'?this.active:this.queued)?.jobId;
   if(!data.job_id)return;
   question=mode==='stop'?'Остановить текущий бэкап '+vm+'?':'Снять задание '+vm+' с очереди?';
 }else if(mode==='apply'){
   if(!q('#speed').reportValidity())return;
   data.speed_limit_mbps=q('#speed').valueAsNumber;
 }
 if(question&&!window.confirm(question))return;
 this.busy=true;this.updateControl();
 try{
   status(mode==='refresh'?'Запрашиваем список у Hyper-V…':'Ожидаем подтверждение…');
   await this.h.callService('hvbackup',service,data);
   if(mode==='apply')this.edited=false;
   if(mode==='rule')this.ruleEdited=false;
   if(mode==='save'||mode==='cancel')q('#schedule').hidden=true;
   status({refresh:'Список машин обновлён.',rule:'Расписание «'+vm+'» сохранено в HvBackup.',now:'Запуск принят.',stop:'Остановка запрошена. Дождитесь завершения.',unqueue:'Задание снято с очереди.',save:'Разовый запуск сохранён.',cancel:'Разовый запуск отменён.',apply:data.speed_limit_mbps?'Лимит сохранён для '+vm+'.':'Лимит снят для '+vm+'.'}[mode]);
 }catch(e){status(e.message?.includes('settings_busy')?'Закройте настройки машины в HvBackup и повторите.':e.message||'Проверьте доступ и очередь.')}
 finally{this.busy=false;this.updateControl()}
 };
 for(const k of ['now','stop','unqueue','apply','save','cancel','rule','refresh'])q('#'+k).onclick=()=>send(k);
 this.when=when;this.status=status;
 }
 updateRule(row,a,ready){
 const q=this.q,r=row?.rule||{},source=JSON.stringify([row?.auto,r]),busy=!!this.busy;
 if(!this.ruleEdited&&source!==this.ruleSource){
   this.ruleSource=source;
   q('#mode').value=row?.auto&&r.mode?r.mode:'off';
   q('#first').value=r.time||'03:00';q('#second').value=r.second||'15:00';
   q('#twice').checked=!!r.second;
   const days=String(r.days??'').split(',');
   for(const i of q('#week').querySelectorAll('input'))i.checked=days.includes(i.value);
   q('#interval input').value=r.minutes??60;
 }
 const kind=q('#mode').value,conflict=this.ruleEdited&&this.ruleSource!==source;
 q('#week').hidden=kind!=='weekly';q('#interval').hidden=q('#intervalHelp').hidden=kind!=='interval';
 q('#activeRule').textContent=row?(ready?'Действует · ':'Последние данные · ')+describeRule(row):'';
 q('#times').hidden=!['daily','weekly'].includes(kind);
 q('#first').disabled=q('#twice').disabled=q('#times').hidden;
 q('#second').hidden=q('#second').disabled=q('#times').hidden||!q('#twice').checked;
 q('#interval input').disabled=q('#interval').hidden;
 const weekdays=[...q('#week').querySelectorAll('input')];
 for(const i of weekdays)i.disabled=q('#week').hidden;
 const days=weekdays.filter(i=>i.checked).map(i=>i.value);
 const missing=kind==='weekly'&&!days.length;
 const sameTime=!q('#second').disabled&&q('#first').value===q('#second').value;
 const changed=kind!==(row?.auto?r.mode:'off')||
   (kind==='interval'&&q('#interval input').valueAsNumber!==r.minutes)||
   (!q('#times').hidden&&(q('#first').value!==r.time||(q('#twice').checked?q('#second').value:'')!==(r.second||'')))||
   (kind==='weekly'&&days.sort().join(',')!==String(r.days??'').split(',').sort().join(','));
 q('#reset').hidden=!this.ruleEdited;q('#reset').disabled=busy;
 q('#ruleHint').textContent=!('rulesEnabled' in a)?'Для расписаний и обновления списка нужен HvBackup 1.27.0.':
 !a.rulesEnabled?'В HvBackup → MQTT разрешите менять расписания ВМ.':
 !ready?'Проверьте связь, разрешения и выбор ВМ.':conflict?'График изменён на сервере. Нажмите «Сбросить» для загрузки.':
 missing?'Выберите хотя бы один день недели.':sameTime?'Укажите два разных времени.':
 'Время сервера Hyper-V'+(a.timeZone?' · '+a.timeZone:'');
 q('#fields').disabled=busy||!ready||!a.rulesEnabled||!row?.rule;
 q('#rule').disabled=!this.ruleEdited||!changed||missing||sameTime||conflict||q('#fields').disabled;
 q('#nextRun').textContent=ready&&row?.auto&&row.nextUtc?'Ближайший запуск · '+new Date(row.nextUtc).toLocaleString('ru-RU',{timeZone:this.zone,day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'})+' (время HA)':'';
 }
 updateControl(){
 if(!this.q||!this.h)return;
 const q=this.q,a=this.entity?.attributes||{},vms=list(a.vms);
 const sel=q('#vm'),names=vms.map(v=>v.vm);
 if(JSON.stringify(names)!==this.names){
   const old=sel.value;this.names=JSON.stringify(names);sel.replaceChildren(...names.map(s=>new Option(s,s)));
   if(names.includes(old))sel.value=old;
 }
 const vm=sel.value,row=vms.find(v=>v.vm===vm),key=JSON.stringify([this.selected,vm]);
 if(key!==this.speedKey){this.speedKey=key;this.edited=false;this.ruleEdited=false;this.ruleSource=null;q('#schedule').hidden=true;this.status('')}
 if(!this.edited)q('#speed').value=Number.isInteger(row?.speedLimitMBps)?row.speedLimitMBps:'';
 this.plan=(Array.isArray(a.plans)?a.plans:[a.plan]).find(p=>p?.vm===vm);
 const pending=!!this.plan?.at;
 q('#pending').hidden=!pending;
 if(pending)q('#pending b').textContent=this.plan.vm+' · '+this.when(this.plan.at);
 q('#later').textContent=pending?'Изменить разовый запуск':'Разовый запуск по дате';
 q('#save').textContent=pending?'Перенести':'Назначить';
 const ready=!!row&&['idle','queued','running'].includes(this.entity?.state)&&Math.abs(Date.now()-Date.parse(a.time))<120000&&a.controls===true;
 const control=ready&&a.job_controls===true;
 this.active=a.active?.vm===vm?a.active:null;
 this.queued=list(a.queue).find(j=>j?.vm===vm);
 const running=this.active||list(a.mcp).some(j=>j?.vm===vm);
 const busy=!!this.busy;
 sel.disabled=q('#cancel').disabled=this.shadowRoot.querySelector('#server').disabled=busy;
 q('#now').disabled=!ready||busy||!!running||!!this.queued;
 q('#stop').disabled=busy||!control||!this.active?.jobId||!!this.active.stopping;
 q('#stop').textContent=this.active?.stopping?'Завершение…':'■ Остановить';
 q('#unqueue').hidden=!this.queued;
 q('#unqueue').disabled=busy||!control||!this.queued?.jobId;
 q('#speed').disabled=!control||busy;
 q('#apply').disabled=!control||busy||!q('#speed').validity.valid||q('#speed').valueAsNumber===row?.speedLimitMBps;
 q('#hint').textContent=!ready?'Проверьте связь и разрешение команд.':!('controlEnabled' in a)?'Для остановки и лимита нужен HvBackup 1.26.0.':!control?'В MQTT разрешите «Остановка, очередь и скорость».':'0 — без лимита. Настройка сохраняется для выбранной ВМ.';
 q('#save').disabled=q('#later').disabled=!ready||busy;
 q('#refresh').disabled=busy||!a.refreshEnabled||!a.controls||!['idle','running','queued','error'].includes(this.entity?.state)||!(Math.abs(Date.now()-Date.parse(a.time))<120000);
 this.updateRule(row,a,ready);
 }
 constructor(){super();this.attachShadow({mode:'open'});this.expanded=new Set()}
 static getStubConfig(){return {}}
 setConfig(c){this.cfg={...HvBackupMonitor.getStubConfig(),...c};this.render()}
 getCardSize(){return 12}
 connectedCallback(){clearInterval(this.tick);this.tick=setInterval(()=>this.render(),30000);this.render()}
 disconnectedCallback(){clearInterval(this.tick)}
 set hass(h){
 this.h=h;
 const hosts=Object.keys(h.states).filter(k=>k.startsWith('sensor.')&&h.states[k].attributes.hvbackup_topic).sort();
 const changed=JSON.stringify(hosts)!==JSON.stringify(this.hosts);
 this.hosts=hosts;
 this.selected=this.cfg?.entity||(hosts.includes(this.selected)?this.selected:hosts[0]);
 const e=h.states[this.selected];const dark=h.themes?.darkMode;const zone=h.config?.time_zone;if(!changed&&this.entity===e&&this.dark===dark&&this.zone===zone){this.updateControl();return;}this.entity=e;this.dark=dark;this.zone=zone;this.render()}
 render(){
 if(!this.cfg)return;
 this.classList.toggle('night',!!this.dark);
 const e=this.entity,a=e?.attributes||{},vms=list(a.vms),t=Date.parse(a.time);
 const offline=!e||['unavailable','unknown','offline'].includes(e.state);
 const stale=!Number.isFinite(t)||Math.abs(Date.now()-t)>120000;
 const live=!offline&&!stale;
 const fmt=(x,short=false)=>{const d=new Date(x);return !x||isNaN(d)?'—':d.toLocaleString('ru-RU',{timeZone:this.zone,hour:'2-digit',minute:'2-digit',...(short?{second:'2-digit'}:{day:'2-digit',month:'2-digit'})}).replace(',',' ·')};
 const copies=v=>list(v.destinations).filter(d=>d.count>0&&Date.parse(d.lastUtc)>0);
 const last=vms.flatMap(v=>copies(v).map(d=>({vm:v.vm,time:d.lastUtc}))).sort((x,y)=>Date.parse(y.time)-Date.parse(x.time))[0];
 const next=vms.filter(v=>v.auto&&Date.parse(v.nextUtc)>0).sort((x,y)=>Date.parse(x.nextUtc)-Date.parse(y.nextUtc))[0];
 const low=vms.filter(v=>v.lowSpace).map(v=>v.vm);
 const failed=v=>['error','failed','fail'].includes(v.lastResult)||list(v.destinations).some(d=>d.failed);
 const errors=vms.filter(failed).map(v=>v.vm);
 const notice=(s,bad=false)=>'<div class="alert '+(bad?'error':'')+'">'+esc(s)+'</div>';
 const status=!e?'Нет датчика':offline?'Нет связи':stale?'Нет обновлений':'На связи';
 const active=a.active||list(a.mcp)[0],pct=active?.progress?.percent;
 const row=v=>{
 const ds=list(v.destinations),count=ds.reduce((s,d)=>s+(Number(d.count)||0),0);
 const one=list(a.plans).find(p=>p.vm===v.vm);
 const hours=a.overdue_hours??48;
 const latest=Math.max(0,...ds.map(d=>Date.parse(d.lastUtc)||0))||(v.lastResult==='ok'?Date.parse(v.lastStartUtc):0);
 const due=!live?'Нет свежих данных':!v.auto||v.rule?.mode==='off'?'Автокопирование выключено':!hours?'Контроль срока выключен':!latest?(Date.parse(v.nextUtc)<Date.now()?'Срок пропущен':'Нет данных о копии'):Date.now()-latest>hours*3600000?'Копия старше '+hours+' ч':'Копия в пределах '+hours+' ч';
 return `<details ${this.expanded.has(v.vm)?'open':''}><summary>
 <svg class="machine ${v.power==='Running'?'ok':''}" width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="2" y="4" width="20" height="14" rx="3"/><path d="M8 21h8m-4-3v3M5 14h14"/></svg>
 <div class="name"><b>${esc(v.vm)}</b><small>${v.power==='Running'?'Работает':v.power==='Off'?'Выключена':esc(v.power)}</small><small class="rule-line">${esc(describeRule(v))}</small></div>
 <div class="right"><b class="${failed(v)?'bad':v.lastResult==='ok'?'ok':''}">${failed(v)?'Ошибка':v.lastResult==='ok'?'Успешно':v.lastResult?esc(v.lastResult):count?'Есть копии':'Нет данных'}</b><small>${ds.length?'Копий · '+count:'Нет хранилищ'}</small></div><span class="chev">⌄</span></summary>
 <div class="detail">Последний запуск · ${fmt(v.lastStartUtc)}${v.auto&&v.nextUtc?'<br>Ближайший запуск · '+fmt(v.nextUtc):''}${one?'<br>Разовый запуск · '+fmt(one.at*1000):''}<br>Срок копии · ${esc(due)}
 ${ds.map(d=>'<br>'+esc(paths[d.kind]||d.kind)+' · свободно '+(live&&Number.isFinite(d.freeBytes)?(d.freeBytes/1073741824).toLocaleString('ru-RU',{maximumFractionDigits:2})+' ГиБ':'нет данных')+' · '+esc(d.count??'—')+' шт. · '+(d.failed?'ошибка доступа':fmt(d.lastUtc))).join('')}</div></details>`};
 if(!this.q){this.shadowRoot.innerHTML=`<style>${css}</style><ha-card><div id="overview"></div>
 <details class="manage"><summary>Управление бэкапом<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg></summary>
 <div class="manage-body"><select id="server" aria-label="Сервер"></select><div class="controls"></div></div></details>
 <div id="stamp"></div></ha-card>`;this.initControl()}
 const picker=this.shadowRoot.querySelector('#server');
 picker.hidden=!!this.cfg.entity||!this.hosts?.length;
 const opts=this.hosts||[];
 if(picker.dataset.hosts!==JSON.stringify(opts)){
 picker.dataset.hosts=JSON.stringify(opts);
 picker.replaceChildren(...opts.map(k=>new Option(this.h.states[k].attributes.hvbackup_topic,k)));
 }
 picker.value=this.selected||'';picker.disabled=!!this.busy;
 picker.onchange=()=>{this.selected=picker.value;this.status('');this.q('#schedule').hidden=true;this.hass=this.h};
 this.updateControl();this.shadowRoot.querySelector("#overview").innerHTML=`
 <header>
 <div class="flex hero"><svg width="47" height="50" viewBox="0 0 48 52" fill="none" stroke="#82eed2" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"><path d="M24 3 44 11V23Q44 39 24 49Q4 39 4 23V11Z" fill="#71dfce1a"/><path d="m14 25 7 7 13-15"/></svg>
 <div class="name"><h2>HvBackup · ${esc(a.host||'Hyper-V')}</h2><small>${live?esc(states[e.state]||e.state)+' · В очереди '+list(a.queue).length:'Резервное копирование Hyper-V'}</small></div><span class="pill ${live?'':'off'}">${status}</span></div>
 ${live&&active?`<div style="margin-top:12px">${esc(active.vm)} · ${pct==null?'В работе':esc(pct)+'%'}<progress max="100" ${Number.isFinite(pct)?'value="'+pct+'"':''}></progress></div>`:''}</header>
 <section>${!e?notice('Выберите датчик статуса сервера HvBackup'):!live?notice('Нет свежих данных. Показан последний снимок.'):''}
 ${errors.length?notice('Ошибка копирования или хранилища · '+errors.join(', '),true):''}
 ${low.length?notice('Мало места · '+low.join(', ')):''}
 <div class="stats"><div><small>Последняя копия</small><b>${fmt(last?.time)}</b><small>${esc(last?.vm||'Нет данных')}</small></div><div><small>Следующий запуск</small><b>${live?fmt(next?.nextUtc):'—'}</b><small>${live?esc(next?.vm||'Нет расписания'):'Нет связи'}</small></div></div>
 <h3>Виртуальные машины · ${vms.length}</h3>${vms.map(row).join('')||'<small>Нет машин. Откройте управление и обновите список ВМ.</small>'}</section>
 `;this.shadowRoot.querySelector("#stamp").innerHTML=`<footer class="flex apart"><span>HvBackup ${esc(a.version)}</span><a href="/hvbackup/guide.pdf" target="_blank" rel="noopener" aria-label="Инструкция по подключению HvBackup к Home Assistant (PDF)">Инструкция</a><span>Данные · ${fmt(a.time,live)}</span></footer>`;
 this.shadowRoot.querySelectorAll('#overview details').forEach((d,i)=>d.ontoggle=()=>{if(d.isConnected)this.expanded[d.open?'add':'delete'](vms[i].vm)});
 }
}
if(!customElements.get(tag)){customElements.define(tag,HvBackupMonitor);(window.customCards??=[]).push({type:tag,name:'HvBackup',description:'Резервные копии Hyper-V через MQTT',preview:true})}
