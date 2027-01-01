const drafts = [{},{},{},{}]
const activities = ['Durchsicht','Honigernte','Behandlung','Stockkarte']
let activity=location.hash==='#stockkarte'?3:0
function loadProfile(key){
 if(connected)return state.entries.filter(r=>r.kind==='profile'&&r.hive===hive+1).map(r=>({date:prettyDay(r.date),data:r.values}))
 const raw=localStorage.getItem(key)
 return raw?JSON.parse(raw):[]
}
function stockCard(message=''){
 const current=drafts[hive]
 const profile=activity===3
 const storageKey='standbuch.stockkarte.v1.'+hive
 let versions=[]
 if(profile){
   try{versions=loadProfile(storageKey)}
   catch{view.textContent='Stockkarte nicht lesbar. Bitte Browserspeicher prüfen.';return}
 }
 const biotech=connected&&activity===2&&!!current.biotech
 const draftKey=biotech?'biotechValues':activity
 const values=current[draftKey]??={...versions[0]?.data}
 const today=new Date()
 const iso=d=>[d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')
 current.date??=iso(today)
 view.innerHTML=`<div class="stock">
 <div class="title"><h1>Völkerkontrolle</h1><input aria-label="Datum" type="date"></div>
 <div class="hives"></div><div class="modes"></div>
 <div class="status" role="status"></div>
 <div class="boards"><section></section><section></section></div>
 <div id="more"></div>
 <div class="save"><button>Übernehmen</button><button>Übernehmen & weiter →</button></div>
 <small>Nur in dieser Sitzung · Weiter wechselt zum nächsten Volk.</small>
 <h2 style="margin-top:22px">Verlauf · ${volk(hive)}</h2><div id="history"></div></div>`
 const $=s=>view.querySelector(s)
 const date=$('input')
 date.value=current.date
 date.onchange=()=>{current.date=date.value}
 $('.status').textContent=message
 function button(parent,text,click,on){
   const el=document.createElement('button')
   el.textContent=text
   el.onclick=click
   if(on!==undefined)el.setAttribute('aria-pressed',String(on))
   parent.append(el)
   return el
 }
 colonyIndices().forEach(i=>button($('.hives'),volk(i),()=>{hive=i;stockCard()},hive===i))
 activities.forEach((name,i)=>{
   const tab=button($('.modes'),name,()=>{activity=i;history.replaceState(null,'',i===3?'#stockkarte':'#durchsicht');stockCard()},i===activity)
   tab.insertAdjacentHTML('afterbegin',icon(['check','jar','book','crown'][i]))
 })
 const [left,right]=view.querySelectorAll('section')
 function heading(parent,title,help){
   parent.innerHTML='<h2>'+title+'</h2><small>'+help+'</small>'
 }
 function extra(title){
   const box=document.createElement('details')
   box.innerHTML='<summary>'+title+'</summary>'
   $('#more').append(box)
   return box
 }
 function row(parent,key,cls='binary'){
   const el=document.createElement('div')
   el.className='pick '+cls
   el.setAttribute('role','group')
   el.setAttribute('aria-label',key)
   el.innerHTML='<span>'+key+'</span>'
   parent.append(el)
   return el
 }
 function choose(parent,key,options=['Ja','Nein'],labels){
   const el=row(parent,key,options.length>2?'scale':'binary')
   const caption=el.firstChild
   function refresh(){
     caption.textContent=key
     const idx=options.indexOf(values[key])
     if(labels&&idx>=0){
       const hint=document.createElement('small')
       hint.textContent=labels[idx]
       caption.append(hint)
     }
     Array.from(el.querySelectorAll('button')).forEach((b,i)=>b.setAttribute('aria-pressed',String(i===idx)))
   }
   options.forEach((v,i)=>{
     const b=button(el,v,()=>{
       if(values[key]===v)delete values[key]
       else values[key]=v
       refresh()
     })
     if(labels)b.title=v+' · '+labels[i]
   })
   refresh()
 }
 function count(parent,key,step=1,signed=false){
   const el=row(parent,key)
   const change=by=>{
     const n=Math.round(((values[key]??0)+by)*100)/100
     if(!signed&&n<0)return
     values[key]=n
     refresh()
   }
   button(el,'−',()=>change(-step)).setAttribute('aria-label',key+' vermindern')
   const output=button(el,'',()=>{delete values[key];refresh()})
   output.setAttribute('aria-label',key+' zurücksetzen')
   button(el,'+',()=>change(step)).setAttribute('aria-label',key+' erhöhen')
   function refresh(){
     const n=values[key]
     output.textContent=n===undefined?'–':(signed&&n>0?'+':'')+n.toLocaleString('de-DE')
     output.setAttribute('aria-pressed',String(n!==undefined))
   }
   refresh()
 }
 function input(parent,key,type='text'){
   const label=document.createElement('label')
   label.textContent=key
   const el=document.createElement(type==='note'?'textarea':'input')
   if(type!=='note')el.type=type
   if(type==='number'){el.step='any';el.min=0}
   el.value=values[key]??''
   el.oninput=()=>{if(el.value)values[key]=el.value;else delete values[key]}
   label.append(el);parent.append(label)
 }
 function yearButtons(parent){
   const queen=parent
   queen.className='queen'
   choose(queen,'Jahr',[0,1,2,3].map(n=>String(today.getFullYear()-n)))
   const colors=['Blau','Weiß','Gelb','Rot','Grün']
   queen.querySelectorAll('button').forEach(b=>{
     const year=b.textContent
     b.dataset.color=colors[Number(year)%5]
     b.title=year+' · '+b.dataset.color
     b.setAttribute('aria-label',b.title)
   })
 }
 if(profile){
   heading(left,'Königin',connected?'Notizen zur Königin. Wechsel bitte in den Stammdaten erfassen.':'Woher stammt die Königin dieses Volks?')
   const annual=document.createElement('div')
   left.append(annual)
   yearButtons(annual)
   choose(left,'Herkunft',['Eigenzucht','Zukauf','Schwarm','Sonstige'])
   input(left,'Herkunftsort, Züchter oder Muttervolk')
   input(left,'Linie / Zuchtnummer')
   input(left,'Im Volk seit','date')
   heading(right,'Allgemeiner Eindruck','Wie entwickelt sich das Volk über die Saison?')
   choose(right,'Eindruck',['Schwach','Mittel','Gut','Sehr gut'])
   input(right,'Charakter und Entwicklung','note')
   input(right,'Besonderheiten, Ziele und offene Fragen','note')
   $('.save button').textContent='Speichern'
   $('.save button:last-child').textContent='Speichern & weiter →'
   $('.save + small').textContent='Nur in diesem Browser gespeichert. Jede Änderung bleibt als datierter Eintrag im Verlauf.'
 }else if(activity===0){
   heading(left,'Einschätzung','1 = gering · 4 = gut · erneut tippen zum Abwählen')
   const scale=['1','2','3','4']
   choose(left,'Stärke',scale,['schwach','mäßig','mittel','stark'])
   choose(left,'Wabensitz',scale,['läuft stark','läuft','ruhig','sehr ruhig'])
   choose(left,'Sanftmut',scale,['sehr wehrhaft','wehrhaft','sanft','sehr sanft'])
   choose(left,'Futtermenge',scale,['wenig / fehlt','mäßig','viel','sehr viel'])
   choose(left,'Schwarmneigung',scale,['abgeschwärmt','Zellen ausgebaut','Zellen vorhanden','keine Zellen'])
   heading(right,'Beobachtungen','Ohne Auswahl bleibt der Befund ungeprüft.')
   for(const name of ['Königin gesehen','Eier','Offene Brut','Verdeckelte Brut','Nachschaffungszellen','Schwarmzellen'])choose(right,name)
   const combs=extra('Waben & Fütterung')
   for(const key of ['Besetzte Waben','Bebrütete Waben'])count(combs,key)
   combs.insertAdjacentHTML('beforeend','<small>− entnommen · + gegeben · Zahl antippen zum Löschen</small>')
   for(const key of ['Leerwaben','Mittelwände','Brutwaben'])count(combs,key,1,true)
   for(const key of ['Bienen (kg)','Futterhonig (kg)','Zucker (kg)'])count(combs,key,0.5,true)
   yearButtons(extra('Königin · Jahrgang'))
   choose(extra('Nächste Kontrolle'),'In Tagen',['3','7','10','14'])
 }else if(activity===1){
   heading(left,'Entnahme','Nur die Entnahme dieses Volks erfassen.')
   count(left,'Honigräume')
   count(left,'Honigwaben')
   input(left,'Erntecharge')
   heading(right,'Schleuderung','Gewicht und Wassergehalt können offenbleiben.')
   input(right,'Schleuderung')
   input(right,'Eimerfüllung')
   input(right,'Erntemenge (kg)','number')
   input(right,'Wassergehalt (%)','number')
   input(right,'Honigsorte')
 }else{
   const link=document.createElement('button')
   link.textContent='Maßnahme & Folgetermine planen →'
   link.style.marginBottom='12px'
   link.onclick=()=>navigate(5,true,date.value)
   $('.boards').before(link)
   if(connected){
     const methods=document.createElement('div')
     methods.className='methods'
     $('.boards').before(methods)
     for(const label of ['Arzneimittel','Biotechnisch']){
       const isBio=label==='Biotechnisch'
       button(methods,label,()=>{current.biotech=isBio;stockCard()},biotech===isBio)
     }
   }
   if(biotech){
     date.max=iso(today)
     heading(left,'Durchgeführte Maßnahme','Nur ohne Arzneimittel. Jede zusätzliche Arzneimittelanwendung separat dokumentieren.')
     const group=document.createElement('div')
     group.className='methods';left.append(group)
     for(const name of ['Königin käfigen','Königin freilassen','Totale Brutentnahme']){
       button(group,name,()=>{values.Methode=name;stockCard()},values.Methode===name)
     }
     heading(right,'Nachkontrolle','Optional im Planer vormerken. Den Abstand selbst festlegen.')
     const label=document.createElement('label')
     label.textContent='Folgetermin in Tagen'
     const delay=document.createElement('input')
     delay.type='number';delay.min=1;delay.max=3650;delay.value=values.Folgetermin||''
     delay.oninput=()=>{if(delay.value)values.Folgetermin=delay.value;else delete values.Folgetermin}
     label.append(delay);right.append(label)
   }else{
   heading(left,'Arzneimittelanwendung','Mengen und Zeiten nach tatsächlicher Anwendung eintragen.')
   for(const key of ['Präparat','Präparatecharge','Menge je Volk mit Einheit','Wartezeit laut Packungsbeilage','Anwendende Person'])input(left,key)
   count(left,'Dauer (Tage)')
   heading(right,'Nachweise','Volk und Anwendungsdatum werden oben ausgewählt.')
   for(const key of ['Stand / Flurnummer','Lieferant mit Anschrift','Belegnummer','Tierarzt mit Anschrift, falls nötig','Blattnummer','Halter mit Anschrift'])input(right,key)
   }
 }
 if(!profile){
   const note=extra('Notiz / Diktat')
   if(activity===0)input(note,'Tracht')
   input(note,'Anmerkungen','note')
 }
 if(connected){
   const summary=document.createElement('small')
   const c=assets('colony').find(c=>c.number===hive+1)
   summary.textContent=c.name+' · '+placementText(c.history[0])
   $('.hives').before(summary)
 }
 const prefix=volk(hive)+' · '
 const records=profile?versions.map(v=>v.date+'\n'+Object.entries(v.data).map(([k,val])=>k+': '+val).join('\n')):logs[1].filter(s=>s.startsWith(prefix))
 if(profile)$('.save ~ h2').textContent='Stockkartenverlauf · '+volk(hive)
 $('#history').textContent=records.length?'':'Noch keine Einträge.'
 records.forEach(msg=>{const a=document.createElement('article');a.textContent=msg;$('#history').append(a)})
 if(connected){
   $('.save + small').textContent='Speicherung auf dem Server · Weiter wechselt zum nächsten Volk.'
   $('.save button').textContent='Speichern'
   $('.save button:last-child').textContent='Speichern & weiter →'
 }
 async function save(next){
   if(biotech&&!values.Methode){$('.status').textContent='Bitte eine durchgeführte Maßnahme auswählen.';return}
   const invalid=view.querySelector('input:invalid')
   if(invalid){const box=invalid.closest('details');if(box)box.open=true;invalid.reportValidity();return}
   if(!date.value||!Object.keys(values).length){
     $('.status').textContent='Bitte Datum und mindestens eine Angabe auswählen.'
     $('.status').scrollIntoView({block:'center'});return
   }
   const day=new Date(date.value+'T12:00')
   const parts=Object.entries(values).map(([k,v])=>k+': '+v)
   if(values['In Tagen']){
     day.setDate(day.getDate()+Number(values['In Tagen']))
     parts.push('Nächste Kontrolle: '+day.toLocaleDateString('de-DE'))
   }
   const msg=prefix+date.value.split('-').reverse().join('.')+' · '+activities[activity]+' · '+parts.join(' · ')
   if(connected){
     if(!await persist(biotech?'biotech':kinds[activity],hive,date.value,values))return
   }else{
   if(activity===0 && values['In Tagen']){
     if(!storeSteps([{hive,method:'Durchsicht',task:'Nächste Kontrolle',due:iso(day),start:date.value,days:Number(values['In Tagen'])}]))return
   }
   if(profile){
     try{
       const saved=loadProfile(storageKey)
       if(JSON.stringify(saved)!==JSON.stringify(versions)){
         $('.status').textContent='Stockkarte in einem anderen Tab geändert. Eingaben sichern und neu laden.'
         return
       }
       if(JSON.stringify(values)!==JSON.stringify(saved[0]?.data)){
         saved.unshift({date:date.value.split('-').reverse().join('.'),data:values})
         localStorage.setItem(storageKey,JSON.stringify(saved))
       }
     }catch{
       $('.status').textContent='Speichern fehlgeschlagen. Bitte Browserspeicher prüfen.'
       $('.status').scrollIntoView()
       return
     }
   }else{
     logs[1].unshift(msg)
     if(activity)logs[activity+1].unshift('Entwurf · '+msg)
   }
   }
   delete current[draftKey]
   if(next){hive=colonyIndices()[(colonyIndices().indexOf(hive)+1)%colonyIndices().length];drafts[hive].date??=current.date}
   stockCard(prefix+activities[activity]+' übernommen.')
   window.scrollTo(0,0)
 }
 const buttons=view.querySelectorAll('.save button')
 buttons[0].onclick=()=>save(false)
 buttons[1].onclick=()=>save(true)
}
