const taskKey='standbuch.aufgaben.v1'
function localDay(d=new Date()){
 return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')
}
function afterDays(start,days){
 const date=new Date(start+'T12:00')
 date.setDate(date.getDate()+days)
 return localDay(date)
}
function tasks(){
 if(connected)return state.tasks.slice().sort((a,b)=>Number(!!a.done)-Number(!!b.done)||Number(!a.due)-Number(!b.due))
 return JSON.parse(localStorage.getItem(taskKey)||'[]').sort((a,b)=>Number(!!a.done)-Number(!!b.done)||a.due.localeCompare(b.due))
}
function storeSteps(rows){
 try{
   const all=tasks()
   for(const row of rows){
     if(!all.some(t=>!t.done && t.hive===row.hive && t.method===row.method && t.task===row.task && t.due===row.due)){
       all.push({...row,id:crypto.randomUUID()})
     }
   }
   localStorage.setItem(taskKey,JSON.stringify(all))
   return true
 }catch{alert('Aufgaben konnten nicht gespeichert werden. Bitte Browserspeicher prüfen.');return false}
}
function taskStatus(t){
 if(!t.due)return 'Wartet auf vorherigen Schritt'
 if(t.done)return 'Erledigt'
 return t.due<localDay()?'Überfällig':t.due===localDay()?'Heute':'Geplant'
}
function prettyDay(day){return day.split('-').reverse().join('.')}
function planner(create=false,start=localDay()){
 page=5

 view.innerHTML=`<div class="row"><h1>Maßnahmenplaner</h1><button id="newPlan">+ Maßnahme</button></div>
 <small>Erinnerungen hier im Standbuch oder per Kalenderimport. Telegram ist optional.</small>
 <form id="plan" hidden><section>
 <div class="fields"><label>Volk<select id="colony"></select></label><label>Startdatum<input type="date" required id="start"></label></div>
 <div class="methods"></div><label>Maßnahme<input id="method" required maxlength="90" placeholder="Eigene Methode eintragen"></label>
 <h2>Folgetermine</h2><small>Abstände in Kalendertagen ab Start oder ab Erledigung. Bitte Fristen selbst festlegen. Der Plan dokumentiert keine Arzneimittelanwendung.</small>
 <div id="steps"></div><button type="button" class="muted" id="addStep">+ Weiterer Schritt</button>
 <button type="submit">Plan speichern</button></section></form>
 <section id="agenda"></section>`
 const el=id=>document.getElementById(id)
 function togglePlan(open){
   el('plan').hidden=!open
   el('newPlan').textContent=open?'Schließen':'+ Maßnahme'
   el('newPlan').setAttribute('aria-expanded',String(open))
 }
 el('newPlan').onclick=()=>colonyIndices().length?togglePlan(el('plan').hidden):navigate(6)
 togglePlan(create)
 colonyIndices().forEach(i=>el('colony').add(new Option(volk(i),i,false,i===hive)))
 el('start').value=start
 for(const name of ['Königin käfigen','Totale Brutentnahme','Schwammtuch','Eigene Methode']){
   const b=document.createElement('button')
   b.type='button';b.textContent=name;b.className='muted'
   b.onclick=()=>{el('method').value=name==='Eigene Methode'?'':name;if(!el('method').value)el('method').focus()}
   view.querySelector('.methods').append(b)
 }
 function addStep(){
   const row=document.createElement('article')
   row.innerHTML=`<div class="fields"><label>Aufgabe<input required maxlength="160" placeholder="Was ist zu tun?"></label>
   <label>Abstand in Tagen<input type="number" min="0" max="3650" required inputmode="numeric"></label></div>
   <div class="row"><b></b><button type="button" class="muted">Entfernen</button></div>`
   row.querySelector('button').onclick=()=>{if(el('steps').children.length>1)row.remove();else row.querySelectorAll('input').forEach(i=>i.value='');preview()}
   if(connected)row.insertAdjacentHTML('beforeend','<label>Bezug<select><option value="start">Ab Startdatum</option><option value="after">Ab Erledigung des vorigen Schritts</option></select></label>')
   el('steps').append(row)
   preview()
 }
 function preview(){
   for(const row of el('steps').children){
     const n=row.querySelector('input[type=number]')
     const ref=row.querySelector('select')
     if(ref){ref.disabled=row===el('steps').firstElementChild;if(ref.disabled)ref.value='start'}
     row.querySelector('b').textContent=ref?.value==='after'?'Termin nach Erledigung':el('start').value&&n.validity.valid?prettyDay(afterDays(el('start').value,+n.value)):''
   }
 }
 addStep()
 el('addStep').onclick=addStep
 el('plan').oninput=preview
 el('plan').onsubmit=async e=>{
   e.preventDefault()
   const start=el('start').value,method=el('method').value.trim()
   const rows=Array.from(el('steps').children,row=>{
     const [action,n]=row.querySelectorAll('input')
     return {after:row.querySelector('select')?.value==='after',hive:+el('colony').value,method,start,task:action.value.trim(),days:+n.value,due:afterDays(start,+n.value)}
   })
   if(!method||rows.some(r=>!r.task))return alert('Bitte Maßnahme und Aufgaben benennen.')
   if(connected?await persist('plan',rows[0].hive,start,{method,steps:rows.map(({task,days,after})=>({task,days,after}))}):storeSteps(rows)){hive=rows[0].hive;show(5)}
 }
 function render(){
   const agenda=el('agenda')
   agenda.innerHTML='<h2>Aufgaben aller Völker</h2>'
   let list
   try{list=tasks()}catch{agenda.append('Aufgaben nicht lesbar. Bitte Browserspeicher prüfen.');return}
   if(!list.length)agenda.append('Noch keine Aufgaben. Lege eine Maßnahme mit einem oder mehreren Folgeterminen an.')
   for(const t of list){
     const item=document.createElement('article')
     item.innerHTML='<strong></strong><h2></h2><small></small><div class="methods"><button></button><button class="muted">Kalender (.ics)</button><button class="muted">Löschen</button></div>'
     item.querySelector('strong').textContent=taskStatus(t)+(t.due?' · '+prettyDay(t.due):'')+' · '+volk(t.hive)
     item.querySelector('h2').textContent=t.task
     item.querySelector('small').textContent=t.method+' · Start '+prettyDay(t.start)+(t.after?' · Tage nach Vorgänger: ':' · Tag ')+t.days+(t.failed?' · Telegram fehlgeschlagen':t.notified?' · Telegram gesendet':'')+(t.done?' · Erledigt am '+prettyDay(t.done):'')
     const [done,cal,remove]=item.querySelectorAll('button')
     done.disabled=cal.disabled=!t.due
     done.textContent=t.done?'Wieder öffnen':'Erledigt'
     function change(drop){
       try{
         const latest=tasks()
         const found=latest.find(r=>r.id===t.id)
         if(found&&!drop)found.done=t.done?null:localDay()
         localStorage.setItem(taskKey,JSON.stringify(drop?latest.filter(r=>r.id!==t.id):latest))
         render()
       }catch{alert('Änderung konnte nicht gespeichert werden.')}
     }
     if(connected)remove.remove()
     done.onclick=async()=>{
       if(!connected)return change(false)
       try{
         await api('/api/tasks/'+t.id+'/',{version:t.version,done:!t.done})
         await refresh()
         render()
       }catch(error){alert(error.message)}
     }
     remove.onclick=()=>{if(confirm('Diese Aufgabe löschen? Bereits importierte Kalendertermine bleiben bestehen.'))change(true)}
     cal.onclick=()=>exportTask(t)
     agenda.append(item)
   }
 }
 render()
}
function exportTask(t){
 const clean=s=>s.replace(/\\/g,'\\\\').replace(/[,;]/g,'\\$&').replace(/[\r\n]/g,' ')
 const stamp=new Date().toISOString().replace(/[-:]/g,'').split('.')[0]+'Z'
 const when=t.due.replaceAll('-','')
 const lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Standbuch//Planer//DE','BEGIN:VEVENT','UID:'+t.id+'@standbuch',
   'DTSTAMP:'+stamp,'DTSTART:'+when+'T090000','DTEND:'+when+'T091500',
   'SUMMARY:'+volk(t.hive)+' - '+clean(t.task),'DESCRIPTION:'+clean(t.method),
   'BEGIN:VALARM','TRIGGER:-PT15M','ACTION:DISPLAY','DESCRIPTION:Standbuch','END:VALARM','END:VEVENT','END:VCALENDAR','']
 const link=document.createElement('a')
 link.href=URL.createObjectURL(new Blob([lines.join('\r\n')],{type:'text/calendar;charset=utf-8'}))
 link.download='Volk-0'+(t.hive+1)+'-'+t.due+'.ics';link.click()
 setTimeout(()=>URL.revokeObjectURL(link.href),10000)
}
