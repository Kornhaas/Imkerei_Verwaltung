async function medicineBook(){
 const panel=document.createElement('section')
 panel.className='ledger'
 view.querySelector('h1').after(panel)
 panel.innerHTML='<div class="row"><h2>Nachweise</h2><a href="/api/medicines/export/">Archiv mit Belegen</a><button>Drucken</button></div><small>Pro Volk und Anwendung einen Entwurf anlegen. Originale bleiben bei einer Berichtigung erhalten.</small>'
 panel.querySelector('button').onclick=()=>window.print()
 const draft=view.querySelector('form')
 draft.querySelector('button').textContent='Entwurf speichern'
 const choice=document.createElement('select')
 choice.setAttribute('aria-label','Volk für Entwurf')
 for(const i of colonyIndices())choice.add(new Option(volk(i),i,false,i===hive))
 choice.onchange=()=>{hive=Number(choice.value);show(3)}
 draft.prepend(choice)
 if(!choice.options.length)draft.hidden=true
 for(const label of ['Anwendungsdatum','Präparat'])draft.elements.namedItem(label).required=true
 let archive
 try{archive=await api('/api/medicines/')}catch{panel.append('Archiv nicht verfügbar');return}
 if(!panel.isConnected)return
 const entries=state.entries.filter(e=>['treatment','medicine'].includes(e.kind))
 const replaced=new Set(archive.records.map(r=>r.previous))
 function button(item,label,click){
   const b=document.createElement('button')
   b.textContent=label;b.onclick=click;item.append(b)
 }
 function editor(item,e,prior){
   if(item.querySelector('form'))return
   const f=document.createElement('form')
   item.append(f)
   const values=prior?.values||e.values
   const grid=document.createElement('div')
   grid.className='fields'
   f.append(grid)
   for(const name of [...archive.required,'Tierarzt mit Anschrift, falls nötig','Zusatzauflagen']){
     const label=document.createElement('label')
     label.textContent=name
     const el=document.createElement('input')
     el.name=name;el.required=archive.required.includes(name)
     if(name==='Erwerbsdatum'){el.type='date';el.max=e.date}
     if(name==='Dauer (Tage)'){el.type='number';el.min=1}
     el.value=values[name]??''
     label.append(el);grid.append(label)
   }
   f.insertAdjacentHTML('beforeend','<label>Früheste manuelle Prüfung der Freigabe<input type="date" name="until" required></label><label>Erwerbsbeleg (PDF, JPG oder PNG, max. 4 MiB)<input type="file" name="proof" accept=".pdf,.jpg,.jpeg,.png" required></label>')
   if(prior)f.insertAdjacentHTML('beforeend','<label>Grund der Berichtigung<input name="reason" required></label>')
   f.insertAdjacentHTML('beforeend','<button>Nachweis abschließen</button><button type="button" class="muted">Abbrechen</button>')
   f.querySelector('[type=button]').onclick=()=>f.remove()
   f.onsubmit=async ev=>{
     ev.preventDefault()
     const {proof,until,reason,...fields}=Object.fromEntries(new FormData(f))
     if(proof.size>4194304)return alert('Beleg ist zu groß.')
     if(!confirm('Diese Fassung dauerhaft abschließen?'))return
     f.inert=true
     try{
       const encoded=await new Promise((resolve,reject)=>{
         const reader=new FileReader()
         reader.onload=()=>resolve(reader.result.split(',')[1])
         reader.onerror=reject;reader.readAsDataURL(proof)
       })
       await api('/api/medicines/',{entry:e.request_id,values:Object.fromEntries(Object.entries(fields).filter(([,v])=>v.trim())),proof:encoded,until,previous:prior?.id,reason})
       show(3)
     }catch(err){alert(err.message);f.inert=false}
   }
 }
 for(const e of entries){
   const versions=archive.records.filter(r=>r.entry===e.request_id)
   const item=document.createElement('article')
   const title=document.createElement('h2')
   title.textContent=volk(e.hive-1)+' · '+prettyDay(e.date)+' · '+(versions[0]?.values.Präparat||e.values.Präparat||'Anwendung')
   item.append(title);panel.append(item)
   if(!versions.length)button(item,'Entwurf vervollständigen',()=>editor(item,e,null))
   for(const r of versions){
     const details=document.createElement('details')
     const summary=document.createElement('summary')
     summary.textContent=(replaced.has(r.id)?'Berichtigt':r.released?'Geprüft am '+prettyDay(r.released):'Gesperrt · Prüfung frühestens '+prettyDay(r.until))+' · '+new Date(r.created).toLocaleString('de-DE')
     details.append(summary)
     const body=document.createElement('p')
     body.textContent=Object.entries(r.values).map(([k,v])=>k+': '+v).join('\n')+'\n'+r.reason+(r.release_note?'\nFreigabe · '+r.release_note:'')+'\nSHA-256 '+r.checksum
     const link=document.createElement('a')
     link.href='/api/medicines/'+r.id+'/';link.textContent='Beleg herunterladen'
     details.append(body,link);item.append(details)
     if(!replaced.has(r.id)){
       button(item,'Berichtigen',()=>editor(item,e,r))
       if(!r.released&&r.until<=localDay())button(item,'Freigabe prüfen',async()=>{
         const note=prompt('Wartezeit und alle Produktauflagen geprüft? Begründung zur Freigabe:')
         if(note)try{await api('/api/medicines/'+r.id+'/release/',{note});show(3)}catch(err){alert(err.message)}
       })
     }
   }
 }
 if(!entries.length)panel.append('Noch keine Anwendungen dokumentiert.')
}
