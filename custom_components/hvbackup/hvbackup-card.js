// HvBackup 1.26 · MQTT
const tag='hvbackup-monitor';
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
const list=x=>Array.isArray(x)?x:[];
const states={idle:'Ожидание',running:'Копирование',queued:'В очереди',loading:'Обновление',restoring:'Восстановление',error:'Ошибка хоста'};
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
.controls{padding:13px 18px 16px;border-top:1px solid var(--line)}
.pick{font-weight:650;margin-bottom:10px}.buttons{display:grid;grid-template-columns:1fr 1fr;gap:8px}
button,input,select{font:600 13px "Segoe UI",sans-serif;background:var(--tile);border:0;border-radius:11px;color:var(--ink);padding:10px 7px;cursor:pointer;min-width:0;min-height:40px}
select,input{flex:1}button:disabled,input:disabled,select:disabled{opacity:.5;cursor:default}#now,#save{background:#087667;color:white}
#pending,#schedule,[role=status]:not(:empty){margin-top:10px}#pending{color:var(--teal);overflow-wrap:anywhere}#cancel,#stop,#unqueue{color:var(--bad);background:var(--rose)}
#later,#unqueue{width:100%;margin-top:8px}#speed{max-width:94px;text-align:center;cursor:text}#apply{color:var(--teal)}
.rate{margin-top:11px;font-size:13px;justify-content:space-between}.rate label{flex:1}.controls small{color:var(--mut);margin-top:5px}.controls [hidden]{display:none}
@container(max-width:355px){header,section,.controls{padding:13px}section{padding-bottom:4px}.stats b{font-size:14px}.stats div{padding:9px}.machine{display:none}h2{font-size:22px}header svg{display:none}.flex,summary{gap:6px}#speed{max-width:76px}.rate label{font-size:12px}}
`;
class HvBackupMonitor extends HTMLElement{
 initControl(){
 const p=this.shadowRoot.querySelector('.controls');
 p.innerHTML=`<div class="flex pick"><label for="vm">Бэкап ВМ</label><select id="vm" aria-label="Выбор ВМ"></select></div>
 <div class="buttons"><button id="now">▷ Запустить сейчас</button><button id="stop">■ Остановить</button></div>
 <button id="unqueue" hidden>Убрать из очереди</button>
 <div class="flex rate"><label for="speed">Лимит, МБ/с</label><input id="speed" type="number" required min="0" max="100000" step="1" inputmode="numeric" placeholder="—"><button id="apply">Применить</button></div>
 <small id="hint"></small><button id="later">Назначить время</button>
 <div hidden id="schedule"><div class="flex"><input type="time" aria-label="Время запуска" required><button id="save">Назначить</button></div><small>Один раз · местное время устройства</small></div>
 <div id="pending" hidden><div class="flex apart"><b></b><button id="cancel">Отменить</button></div></div><small role="status"></small>`;
 const q=s=>p.querySelector(s);this.q=q;
 const status=s=>q('[role=status]').textContent=s;
 const when=at=>new Date(at*1000).toLocaleString('ru-RU',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'});
 const clock=q('#schedule input');
 q('#vm').onchange=()=>{q('#schedule').hidden=true;status('');this.updateControl()};
 q('#speed').oninput=()=>{this.edited=true;this.updateControl()};
 q('#later').onclick=()=>{q('#schedule').hidden=!q('#schedule').hidden;if(!clock.value)clock.value=new Date(Date.now()+3600000).toTimeString().slice(0,5)};
 const send=async mode=>{
 if(this.busy||q('#'+mode).disabled)return;
 const vm=mode==='cancel'?this.plan.vm:q('#vm').value;
 const action={now:'start',stop:'stop',unqueue:'dequeue',save:'schedule',cancel:'cancel',apply:'speed'}[mode];
 const data={entity_id:this.selected,vm,action};
 let question='Запустить внеочередной бэкап '+vm+' сейчас?';
 if(mode==='save'){
   if(!clock.reportValidity())return;
   const [hours,minutes]=clock.value.split(':').map(Number), d=new Date();
   d.setHours(hours,minutes,0,0);if(+d<=Date.now())d.setDate(d.getDate()+1);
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
 if(mode!=='apply'&&!window.confirm(question))return;
 this.busy=true;this.updateControl();
 try{
   status('Ожидаем подтверждение…');
   await this.h.callService('hvbackup','backup',data);
   if(mode==='apply')this.edited=false;
   q('#schedule').hidden=true;
   status({now:'Запуск принят.',stop:'Остановка запрошена. Дождитесь завершения.',unqueue:'Задание снято с очереди.',save:'Разовый запуск сохранён.',cancel:'Разовый запуск отменён.',apply:data.speed_limit_mbps?'Лимит сохранён для '+vm+'.':'Лимит снят для '+vm+'.'}[mode]);
 }catch(e){status(e.message||'Проверьте доступ и очередь.')}
 finally{this.busy=false;this.updateControl()}
 };
 for(const k of ['now','stop','unqueue','apply','save','cancel'])q('#'+k).onclick=()=>send(k);
 this.when=when;this.status=status;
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
 if(key!==this.speedKey){this.speedKey=key;this.edited=false;this.status('')}
 if(!this.edited)q('#speed').value=Number.isInteger(row?.speedLimitMBps)?row.speedLimitMBps:'';
 this.plan=a.plan;
 const pending=!!this.plan?.at;
 q('#pending').hidden=!pending;
 if(pending){q('#pending b').textContent=this.plan.vm+' · '+this.when(this.plan.at);q('#schedule').hidden=true}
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
 q('#save').disabled=q('#later').disabled=!ready||busy||pending;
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
 return `<details ${this.expanded.has(v.vm)?'open':''}><summary>
 <svg class="machine ${v.power==='Running'?'ok':''}" width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="2" y="4" width="20" height="14" rx="3"/><path d="M8 21h8m-4-3v3M5 14h14"/></svg>
 <div class="name"><b>${esc(v.vm)}</b><small>${v.power==='Running'?'Работает':v.power==='Off'?'Выключена':esc(v.power)} · ${v.auto?'Авто':'Вручную'}</small></div>
 <div class="right"><b class="${failed(v)?'bad':v.lastResult==='ok'?'ok':''}">${failed(v)?'Ошибка':v.lastResult==='ok'?'Успешно':v.lastResult?esc(v.lastResult):count?'Есть копии':'Нет данных'}</b><small>${ds.length?'Копий · '+count:'Нет хранилищ'}</small></div><span class="chev">⌄</span></summary>
 <div class="detail">Последний запуск · ${fmt(v.lastStartUtc)}<br>Расписание · ${v.auto?fmt(v.nextUtc):'выключено'}
 ${ds.map(d=>'<br>'+esc(paths[d.kind]||d.kind)+' · свободно '+(live&&Number.isFinite(d.freeBytes)?(d.freeBytes/1073741824).toLocaleString('ru-RU',{maximumFractionDigits:2})+' ГиБ':'нет данных')+' · '+esc(d.count??'—')+' шт. · '+(d.failed?'ошибка доступа':fmt(d.lastUtc))).join('')}</div></details>`};
 if(!this.q){this.shadowRoot.innerHTML=`<style>${css}</style><ha-card><select id="server" aria-label="Сервер"></select><div id="overview"></div><div class="controls"></div><div id="stamp"></div></ha-card>`;this.initControl()}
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
 <h3>Виртуальные машины · ${vms.length}</h3>${vms.map(row).join('')||'<small>Ожидание списка ВМ</small>'}</section>
 `;this.shadowRoot.querySelector("#stamp").innerHTML=`<footer class="flex apart"><span>HvBackup ${esc(a.version)}</span><a href="/hvbackup/guide.pdf" target="_blank" rel="noopener" aria-label="Инструкция по подключению HvBackup к Home Assistant (PDF)">Инструкция</a><span>Данные · ${fmt(a.time,live)}</span></footer>`;
 this.shadowRoot.querySelectorAll('details').forEach((d,i)=>d.ontoggle=()=>{if(d.isConnected)this.expanded[d.open?'add':'delete'](vms[i].vm)});
 }
}
if(!customElements.get(tag)){customElements.define(tag,HvBackupMonitor);(window.customCards??=[]).push({type:tag,name:'HvBackup',description:'Резервные копии Hyper-V через MQTT',preview:true})}
