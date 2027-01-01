const movementNames={harvest:'Schleuderung',bulk:'Umfüllen / Mischen',fill:'Abfüllen',block:'Sperren',stock:'Nachfüllen',sale:'Verkauf',count:'Zählbestand',return:'Rücknahme',break:'Bruch',gift:'Geschenk',opening:'Altbestand',match:'Altbestand zuordnen'}
function euros(n){return (n/100).toLocaleString('de-DE',{style:'currency',currency:'EUR'})}
async function honeyBook(shop=false){
 if(shop)view.innerHTML='<h1>Verkaufshäuschen</h1>'
 const main=document.createElement('section')
 view.querySelector('h1').after(main)
 if(!shop){
   const old=view.querySelector('form').closest('section')
   const fold=document.createElement('details')
   fold.hidden=!colonyIndices().length
   fold.innerHTML='<summary>Ergänzende Honigbuchnotiz ohne Bestandsänderung</summary>'
   old.before(fold);fold.append(old)
 }
 let data
 try{data=await api('/api/honey/')}catch{main.textContent='Bestände konnten nicht geladen werden.';return}
 if(!main.isConnected)return
 const lots=Object.values(data.lots)
 const ready=lots.filter(l=>['fill','opening'].includes(l.kind))
 const bulk=lots.filter(l=>l.remaining>0&&!l.blocked)
 const add=(parent,tag,text='')=>{
   const el=document.createElement(tag);el.textContent=text;parent.append(el);return el
 }
 if(shop){
   add(main,'h2',ready.reduce((n,r)=>n+r.shelf,0)+' Gläser im Häuschen')
   add(main,'p','Warenwert '+euros(ready.reduce((n,r)=>n+r.shelf*r.price,0))+' · Bestätigte Verkäufe '+euros(data.sales))
   for(const r of ready)add(main,'article',r.variety+' · '+r.code+' · '+r.shelf+' × '+r.size+' g · '+euros(r.price)+' je Glas · '+euros(r.price*1000/r.size)+'/kg'+(r.blocked?' · GESPERRT':'')+(r.difference?' · Differenz '+r.difference:''))
 }else add(main,'h2','Chargen und Füllungen')
 if(!shop){
   const links=add(main,'div');links.className='methods'
   const print=add(links,'a','Druckansicht');print.href='/honigbuch/';print.target='_blank';print.rel='noopener'
   add(links,'a','Honigbuch als ZIP').href='/honigbuch/export/'
 }
 const bar=add(main,'div');bar.className='methods'
 const panel=add(main,'div')
 for(const name of shop?['stock','sale','count','return','break','gift','opening','match']:['harvest','bulk','fill','block']){
   const b=add(bar,'button',movementNames[name]);b.className='muted'
   if(name==='harvest'&&!colonyIndices().length)b.disabled=true
   b.onclick=()=>editor(name)
 }
 function editor(action){
   panel.replaceChildren()
   add(panel,'h2',movementNames[action])
   const f=add(panel,'form')
   const grid=add(f,'div');grid.className='fields'
   const numbered=[]
   function field(key,title,type='text',value='',required=true){
     const el=add(add(grid,'label',title),'input')
     el.type=type;el.name=key;el.required=required;el.value=value
     if(type==='number'){el.min=0;numbered.push(key)}
     if(key==='date')el.max=localDay()
     return el
   }
   field('date','Datum','date',localDay())
   if(['harvest','opening','bulk','fill'].includes(action)){
     field('code','Neuer eindeutiger Code').placeholder='z. B. S01, F01 oder L-27-001'
   }else{
     const code=add(add(grid,'label','Los / Charge'),'select');code.name='code';code.required=true
     for(const r of action==='block'?lots:action==='match'?ready.filter(r=>r.kind==='opening'&&r.shelf):ready)code.add(new Option(r.code+' · '+r.variety,r.code))
   }
   if(['harvest','opening'].includes(action))field('variety','Sorte / Tracht')
   if(action==='harvest'){
     field('grams','Erntemenge (g)','number')
     const water=field('water','Wassergehalt (%)','number','',false)
     water.max=100;water.step='0.01'
     const choices=add(f,'div');choices.className='methods'
     for(const i of colonyIndices()){
       const b=add(choices,'button',volk(i));b.type='button'
       b.setAttribute('aria-pressed',String(i===hive))
       b.onclick=()=>b.setAttribute('aria-pressed',String(b.getAttribute('aria-pressed')!=='true'))
       b.dataset.number=i+1
     }
   }
   if(action==='bulk')field('bucket','Behälternummer')
   if(action==='fill'){
     field('mhd','MHD','date')
     field('labels','Kontrollnummern / Bereich','text','',false)
   }
   if(['fill','opening'].includes(action)){
     field('size','Glasgröße (g)','number',500)
     field('price','Preis pro Glas (Cent)','number')
   }
   if(shop||action==='fill')field('count','Gläser','number')
   if(action==='opening')add(f,'small','Ohne Herkunft bleiben diese Gläser für Verkäufe gesperrt.')
   if(['bulk','fill'].includes(action)){
     field('loss','Verlust (g) · Grund in Notiz','number',0)
     add(f,'h2','Entnommene Mengen in Gramm')
     if(!bulk.length)add(f,'p','Keine verfügbaren Quellen.')
     for(const r of bulk){
       const el=add(add(f,'label',r.code+' · '+r.variety+' · verfügbar '+r.remaining+' g'),'input')
       el.type='number';el.min=0;el.max=r.remaining;el.dataset.source=r.code
     }
   }
   if(action==='match'){
     add(f,'small','Nur mit Beleg. Das nacherfasste Los muss bei der Eröffnung bereits abgefüllt gewesen sein. Sorte, Preis und Größe müssen stimmen. Die Gläser werden vom Lager ins Häuschen umgebucht und aus dem Altbestand entfernt.')
     const target=add(add(grid,'label','Belegtes Abfülllos'),'select');target.name='target';target.required=true
     for(const r of ready.filter(r=>r.kind==='fill'&&!r.blocked&&r.store))target.add(new Option(r.code+' · '+r.variety,r.code))
   }
   field('note','Notiz / Abgabeweg / Grund','text','',['block','match'].includes(action))
   const submit=add(f,'button','Buchen')
   let lastBody,request
   f.onsubmit=async e=>{
     e.preventDefault()
     const values=Object.fromEntries(new FormData(f))
     values.action=action
     values.code=values.code.trim().toUpperCase()
     for(const key of numbered){if(values[key]==='')delete values[key];else values[key]=Number(values[key])}
     if(action==='harvest')values.hives=Array.from(f.querySelectorAll('[aria-pressed=true]'),b=>Number(b.dataset.number))
     if(['bulk','fill'].includes(action))values.sources=Object.fromEntries(Array.from(f.querySelectorAll('[data-source]')).filter(n=>Number(n.value)>0).map(n=>[n.dataset.source,Number(n.value)]))
     if(action==='block'&&!confirm('Diese Charge und alle Folgechargen dauerhaft sperren?'))return
     const body=JSON.stringify(values)
     if(body!==lastBody){request=crypto.randomUUID();lastBody=body}
     submit.disabled=true
     try{await api('/api/honey/',{request,...values});show(shop?4:2)}
     catch(err){alert('Buchung nicht bestätigt. Bitte Mengen, Datum und Sperren prüfen. '+err.message);submit.disabled=false}
   }
 }
 const search=add(add(main,'label','Rückverfolgung · Code oder Glasnummer'),'input')
 search.type='search';search.placeholder='Los oder Los-007'
 const results=add(main,'div')
 function trace(){
   results.replaceChildren()
   const q=search.value.trim().toUpperCase()
   const found=lots.filter(r=>!q||r.code===q||r.count&&q.startsWith(r.code+'-')&&/^\d+$/.test(q.slice(r.code.length+1))&&Number(q.slice(r.code.length+1))>=1&&Number(q.slice(r.code.length+1))<=r.count)
   if(!found.length)add(results,'p','Keine passenden Chargen.')
   for(const lot of found.reverse()){
     const d=add(results,'details')
     d.open=!!q
     add(d,'summary',lot.code+' · '+lot.variety+' · '+(lot.kind==='fill'||lot.kind==='opening'?lot.store+' Lager / '+lot.shelf+' Häuschen':lot.remaining+' g')+(lot.blocked?' · GESPERRT':''))
     add(d,'p','Völker: '+(lot.hives.join(', ')||'unbekannt')+' · Herkunft: '+(lot.ancestors.join(', ')||'—')+' · Folgechargen: '+(lot.descendants.join(', ')||'—'))
     if(lot.hold)add(d,'strong','Arzneimittelprüfung offen')
     const chain=[lot.code,...lot.descendants]
     for(const row of data.events.filter(r=>chain.includes(r.code)||r.action==='match'&&chain.includes(r.target))){
       const notes=[row.action==='match'&&('→ '+row.target),row.note,row.bucket,row.labels,row.mhd&&'MHD '+prettyDay(row.mhd),row.water!==undefined&&row.water+' %',row.grams&&row.grams+' g',row.count!==undefined&&row.count+' Gläser',row.sources&&Object.entries(row.sources).map(([k,n])=>k+' '+n+' g').join(', '),row.loss&&row.loss+' g Verlust'].filter(Boolean)
       add(d,'article',[prettyDay(row.date),movementNames[row.action],row.code,...notes].join(' · '))
     }
   }
 }
 search.oninput=trace;trace()
}
