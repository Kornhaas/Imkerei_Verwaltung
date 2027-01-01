function readings(i){
 if(!connected)return weights[i]||[]
 const c=assets('colony').find(c=>c.number===i+1)
 return state.sensors.find(s=>s.metric==='weight'&&s.colony===c?.id)?.series||[]
}
function measurementCard(i){
 const a=readings(i)
 const c=connected&&assets('colony').find(c=>c.number===i+1)
 const stale=connected&&state.sensors.find(s=>s.metric==='weight'&&s.colony===c.id)?.stale
 const label=a[6]==null?'Ohne Messwert':stale?'Veraltet':a[5]==null?'Kein Vortageswert':((a[6]>a[5]?'+':'')+kg(a[6]-a[5])+' / Tag')
 return `<button class="card" aria-pressed="${i===hive}" onclick="selectHive(${i})">
 ${icon('hive')}<span>${volk(i)}</span><strong>${a[6]!=null?kg(a[6]):'—'}</strong>
 <small>${label}</small></button>`
}
function sensorPanel(){
 const panel=view.querySelector('.facts')
 panel.innerHTML='<section><h2>Sensoren</h2><small>Zuordnung gilt für neue Werte bis zum nächsten Wechsel der Belegung. Nach einem Wechsel bitte erneut zuordnen.</small></section><section><h2>Trachtkalender</h2><small>Unter Durchsicht → Notiz / Diktat die beobachtete Blüte erfassen.</small></section>'
 const box=panel.firstElementChild
 if(!state.sensors.length)box.append('Noch keine Messwerte importiert.')
 for(const s of state.sensors){
   const item=document.createElement('article')
   const time=s.at?new Date(s.at).toLocaleString('de-DE'):''
   const value=s.value==null?({range:'Unplausibel',unit:'Einheit prüfen',missing:'Fehlt'}[s.quality]):s.value.toLocaleString('de-DE')+' '+s.unit
   item.textContent=s.entity+'\n'+value+' · '+time+(s.stale?' · Veraltet':'')
   const select=document.createElement('select')
   select.setAttribute('aria-label','Zuordnung '+s.entity)
   select.add(new Option('Nicht zugeordnet',''))
   for(const c of assets('colony').filter(c=>!c.archived))select.add(new Option(c.name,c.id))
   select.value=s.colony||''
   select.onchange=async()=>{
     if(!confirm('Diese Zuordnung für künftige Messwerte übernehmen?')){select.value=s.colony||'';return}
     try{
       await api('/api/sensors/',{sensor:s.id,colony:select.value,version:s.version})
       await refresh()
       dashboard()
     }catch(e){select.value=s.colony||'';alert(e.message)}
   }
   item.append(select)
   box.append(item)
 }
 const blooms=state.entries.filter(e=>e.kind==='inspection'&&e.values.Tracht).sort((a,b)=>b.date.localeCompare(a.date))
 for(const e of blooms){
   const row=document.createElement('article')
   row.textContent=prettyDay(e.date)+' · '+volk(e.hive-1)+' · '+e.values.Tracht
   panel.lastElementChild.append(row)
 }
}
