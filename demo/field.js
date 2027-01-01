const $=id=>document.getElementById(id)
const say=message=>{$('status').textContent=message}
const today=()=>{
 const d=new Date()
 return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')
}
let db,selected=null
function local(store,op,key){
 return new Promise((resolve,reject)=>{
   const tx=db.transaction(store,op==='getAll'||op==='get'?'readonly':'readwrite')
   const object=tx.objectStore(store)
   const req=key===undefined?object[op]():object[op](key)
   tx.oncomplete=()=>resolve(req.result)
   tx.onabort=()=>reject(Error('Lokales Speichern fehlgeschlagen.'))
 })
}
async function online(){
 const res=await fetch('/api/field/',{cache:'no-store'})
 if(!res.ok)throw Error('Bitte im Standbuch anmelden und erneut versuchen.')
 return res.json()
}
function add(parent,tag,text){
 const node=document.createElement(tag);node.textContent=text;parent.append(node);return node
}
function voice(field){
 const C=window.SpeechRecognition||window.webkitSpeechRecognition
 if(!C||!('processLocally' in C.prototype)){
   say('Bitte die Diktierfunktion der Tastatur verwenden.');field.focus();return
 }
 const recognition=new C()
 recognition.lang='de-DE'
 recognition.processLocally=true
 recognition.onresult=e=>{field.value=(field.value+' '+e.results[0][0].transcript).trim();say('Bitte Diktat vor dem Speichern prüfen.')}
 recognition.onerror=()=>say('Lokale Spracherkennung nicht verfügbar. Tastaturdiktat verwenden.')
 recognition.start()
 say('Ich höre zu …')
}
function form(cols){
 const panel=$('field')
 panel.replaceChildren()
 const box=location.hash.slice(1)
 if(box)selected=cols.find(c=>c.box===box)
 else selected=cols.find(c=>c.id===selected?.id)||cols[0]
 if(!selected){
   if(box)add(panel,'p','Beute nicht zugeordnet. Zuordnungen online aktualisieren.')
   return
 }
 const card=add(panel,'section','')
 const choice=add(card,'div','');choice.className='hives'
 const values={}
 for(const c of cols){
   const b=add(choice,'button','Volk '+c.number)
   b.setAttribute('aria-pressed',String(c===selected))
   b.onclick=()=>{
     if((Object.keys(values).length||note.value)&&!confirm('Ungespeicherte Eingabe verwerfen?'))return
     history.replaceState(null,'','/feld/');selected=c;form(cols)
   }
 }
 add(card,'small','1 = gering, 4 = hoch. Schwarmneigung von 1 (abgeschwärmt) bis 4 (keine Zellen).')
 const day=add(add(card,'label','Datum'),'input','')
 day.type='date';day.value=day.max=today()
 for(const k of ['Stärke','Wabensitz','Sanftmut','Futtermenge','Schwarmneigung','Königin gesehen','Eier','Offene Brut','Verdeckelte Brut','Nachschaffungszellen','Schwarmzellen','In Tagen']){
   const group=add(card,'div','')
   const options=k==='In Tagen'?['3','7','10','14']:['Stärke','Wabensitz','Sanftmut','Futtermenge','Schwarmneigung'].includes(k)?['1','2','3','4']:['Ja','Nein']
   group.className='pick '+(options.length===4?'scale':'binary')
   add(group,'span',k)
   for(const v of options){
     const b=add(group,'button',v)
     b.setAttribute('aria-pressed','false')
     b.onclick=()=>{
       if(values[k]===v)delete values[k];else values[k]=v
       group.querySelectorAll('button').forEach(el=>el.setAttribute('aria-pressed',String(values[k]===el.textContent)))
     }
   }
 }
 const note=add(add(card,'label','Notiz / Tastaturdiktat'),'textarea','')
 note.maxLength=4000
 add(card,'button','Diktieren').onclick=()=>voice(note)
 const save=add(card,'button','Lokal speichern')
 save.onclick=async()=>{
   if(!day.value||!day.checkValidity()||(!note.value.trim()&&!Object.keys(values).length)){say('Datum und Beobachtung erforderlich.');return}
   save.disabled=true
   try{
     const data={...values}
     if(note.value.trim())data.Anmerkungen=note.value.trim()
     await local('queue','put',{id:crypto.randomUUID(),context:selected,hive:selected.number,kind:'inspection',date:day.value,values:data})
     form(cols);await renderQueue()
     say('Auf diesem Gerät gespeichert. Noch nicht übertragen.')
     window.scrollTo(0,0)
   }catch(e){save.disabled=false;say(e.message)}
 }
}
async function renderQueue(){
 const rows=await local('queue','getAll')
 const panel=$('queue')
 panel.textContent=rows.length+' offen'
 for(const r of rows){
   const item=add(panel,'article','Volk '+r.hive+' · '+r.date+'\n'+Object.entries(r.values).map(([k,v])=>k+': '+v).join(' · '))
   const remove=add(item,'button','Manuell übertragen und entfernen')
   remove.className='muted'
   remove.onclick=async()=>{if(confirm('Nur entfernen, wenn bereits separat gesichert. Wirklich entfernen?')){await local('queue','delete',r.id);await renderQueue()}}
 }
 $('sync').textContent='Synchronisieren ('+rows.length+')'
}
async function start(){
 if(!navigator.serviceWorker||!window.indexedDB)throw Error('HTTPS und lokaler Speicher erforderlich.')
 if(!(await navigator.serviceWorker.getRegistration('/feld/'))?.active)await navigator.serviceWorker.register('/sw.js',{scope:'/feld/'})
 await navigator.serviceWorker.ready
 db=await new Promise((resolve,reject)=>{
   const r=indexedDB.open('standbuch-field',1)
   r.onupgradeneeded=()=>{r.result.createObjectStore('queue',{keyPath:'id'});r.result.createObjectStore('stand',{keyPath:'id'})}
   r.onsuccess=()=>resolve(r.result)
   r.onerror=()=>reject(r.error)
 })
 const cols=(await local('stand','get','current'))?.colonies||[]
 form(cols)
 window.addEventListener('hashchange',()=>location.reload())
 await renderQueue()
 say(cols.length?'Stand vorbereitet. Vor der Fahrt Zuordnung aktualisieren.':'Vor der ersten Durchsicht bitte online vorbereiten.')
 $('prepare').onclick=async()=>{
   try{
     const {colonies}=await online()
     if($('field').children.length&&!confirm('Zuordnungen aktualisieren? Ungespeicherte Eingaben werden verworfen.'))return
     await local('stand','put',{id:'current',colonies})
     form(colonies);say(colonies.length+' Völker auf diesem Gerät vorbereitet.')
   }catch{say('Bitte Verbindung und Anmeldung prüfen.')}
 }
 $('clear').onclick=async()=>{
   if((await local('queue','getAll')).length){say('Zuerst offene Einträge übertragen.');return}
   if(confirm('Lokale Zuordnungen und ungespeicherte Eingaben entfernen?')){
     await local('stand','clear');form([]);say('Zuordnungen entfernt.')
   }
 }
 $('sync').onclick=async()=>{
   $('sync').disabled=true
   try{
     const {token}=await online()
     let count=0
     for(const row of await local('queue','getAll')){
       const response=await fetch('/api/entries/',{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':token},body:JSON.stringify(row)})
       if(response.ok&&(await response.json()).id===row.id)await local('queue','delete',row.id)
       else count++
     }
     say(count?count+' Einträge offen. Konto, Belegung und Datum prüfen.':'Alle Einträge vom Server bestätigt.')
   }catch{say('Keine Bestätigung. Bitte Verbindung und Anmeldung prüfen.')}
   finally{$('sync').disabled=false;await renderQueue()}
 }
}
start().catch(e=>say('Offline-Vorbereitung fehlgeschlagen. '+e.message))
