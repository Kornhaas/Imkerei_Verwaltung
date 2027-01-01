const types={colony:['colonies','Völker','Volk'],apiary:['apiaries','Stände','Stand'],box:['boxes','Beuten','Beute'],queen:['queens','Königinnen','Königin']}
function assets(k){return state.stock[types[k][0]]}
function colonyIndices(){return connected?assets('colony').filter(c=>!c.archived).map(c=>c.number-1):[0,1,2,3]}
function volk(i){return 'Volk '+String(i+1).padStart(2,'0')}
const roles=['apiary','box','queen']
function describe(k,id){return assets(k).find(a=>a.id===id)?.name}
function placementText(row){return roles.map(k=>types[k][2]+': '+(describe(k,row?.[k])||'offen')).join(' · ')}
function inventory(kind='colony'){
 const [,plural,singular]=types[kind]
 view.innerHTML='<div class="row heading"><h1>Stammdaten</h1></div><div class="methods"></div><div id="editor"></div><div id="assets"></div>'
 function add(parent,tag,text='',cls=''){
   const el=document.createElement(tag);el.className=cls;el.textContent=text;parent.append(el);return el
 }
 function btn(parent,text,action,cls='muted'){
   const b=add(parent,'button',text,cls);b.type='button';b.onclick=action;return b
 }
 const editor=document.querySelector('#editor')
 async function save(data){
   view.inert=true
   try{
     const result=await api('/api/stock/',data)
     await refresh()
     if(data.action==='colony')hive=assets('colony').find(c=>c.id===result.id).number-1
     inventory(kind)
     add(document.querySelector('#editor'),'strong','Änderung gespeichert.').setAttribute('role','status')
     window.scrollTo(0,0)
   }catch(e){alert(e.message+' Bitte Datum, Namen und Belegung prüfen.')}
   finally{view.inert=false}
 }
 const origins={unknown:'Unbekannt',own:'Nachzucht',split:'Ableger',swarm:'Schwarm',purchase:'Zukauf'}
 const reasons={sale:'Abgabe',loss:'Verlust',other:'Abgang',merge:'Vereinigung'}
 function form(action,item={}){
   editor.replaceChildren()
   const panel=add(editor,'section')
   const titles={edit:'bearbeiten',move:'umsetzen oder umweiseln',end:'abmelden'}
   add(panel,'h2',(item.name||singular)+' '+(titles[action]||'anlegen'))
   const f=add(panel,'form'),grid=add(f,'div','','fields')
   function field(key,label,options,initial=item[key],required=false){
     const wrap=add(grid,'label',label)
     const el=add(wrap,Array.isArray(options)?'select':options==='note'?'textarea':'input')
     if(Array.isArray(options)){
       for(const [v,n] of options)el.add(new Option(n,v))
     }else{
       el.type=options||'text'
       if(options==='date')el.max=localDay()
       if(key==='year'){el.min=1900;el.max=new Date().getFullYear()}
     }
     el.name=key;el.required=required;el.value=initial??''
   }
   function ref(key,k,label,initial=item[key]){
     const opts=assets(k).filter(r=>!r.archived&&r.id!==item.id)
     field(key,label,[['','—'],...opts.map(r=>[r.id,r.name])],initial)
   }
   if(!['move','end'].includes(action)){
     field('name','Bezeichnung','text',item.name,true)
     if(kind==='apiary'){field('location','Adresse / Flurnummer');field('registration','Registriernummer')}
     if(kind==='box'){field('system','Beutensystem');field('serial','Seriennummer')}
     if(kind==='queen'){
       field('year','Jahrgang','number');field('origin','Herkunft');field('breeder','Züchter')
       field('lineage','Linie / Zuchtnummer')
       if(!item.id)ref('mother','queen','Mutterkönigin')
       field('marked','Gezeichnet',[['','Unbekannt'],['true','Ja'],['false','Nein']])
     }
     if(action==='colony'){
       field('origin','Herkunft',Object.entries(origins),'unknown')
       ref('parent','colony','Ursprungsvolk')
     }
     field('notes','Notizen','note')
   }
   if(['colony','move','end'].includes(action))field('date','Wirksam ab','date',localDay(),true)
   if(['colony','move'].includes(action)){
     for(const key of roles)ref(key,key,types[key][2],item.history?.[0]?.[key])
     field('comment','Grund / Beobachtung')
   }
   if(action==='end'){
     field('reason','Grund',[['','Bitte wählen'],...Object.entries(reasons)],'',true)
     ref('target','colony','Bei Vereinigung mit')
   }
   add(f,'button','Speichern').type='submit'
   btn(f,'Abbrechen',()=>editor.replaceChildren())
   f.onsubmit=e=>{
     e.preventDefault()
     const data=Object.fromEntries(new FormData(f))
     if('year' in data)data.year=data.year?Number(data.year):null
     if('marked' in data)data.marked=data.marked?data.marked==='true':null
     save({action,kind,id:item.id,version:item.version,...data})
   }
   editor.scrollIntoView({block:'start'})
 }
 for(const [key,[,label]] of Object.entries(types)){
   btn(view.querySelector('.methods'),label,()=>inventory(key),key===kind?'':'muted').setAttribute('aria-pressed',String(key===kind))
 }
 btn(view.querySelector('.heading'),'+ '+singular,()=>form(kind),'')
 const list=document.querySelector('#assets')
 if(!assets(kind).length)add(list,'p','Noch keine Einträge für '+plural+'.')
 for(const item of assets(kind)){
   const box=add(list,'section')
   add(box,'h2',item.name+(item.archived?' · Archiv':''))
   if(kind==='colony'){
     add(box,'small',[volk(item.number-1),origins[item.origin],describe('colony',item.parent),item.ended&&prettyDay(item.ended),reasons[item.reason],describe('colony',item.target)].filter(Boolean).join(' · '))
     add(box,'p',placementText(item.history[0]))
     const history=add(box,'details')
     add(history,'summary','Zuordnungen und Verlauf')
     for(const h of item.history)add(history,'article',(h.start?prettyDay(h.start):'Beginn offen')+' – '+(h.end?prettyDay(h.end):'heute')+' · '+placementText(h)+' '+h.notes)
     for(const msg of logs[1].filter(m=>m.startsWith(volk(item.number-1)+' · ')))add(history,'article',msg)
   }else{
     add(box,'p',[item.location,item.registration,item.system,item.serial,item.year,item.color,item.origin,item.breeder,item.lineage,item.mother&&('Mutter: '+describe('queen',item.mother)),item.marked===true?'Gezeichnet':item.marked===false?'Ungezeichnet':''].filter(Boolean).join(' · '))
     const users=assets('colony').filter(c=>!c.archived&&c.history[0][kind]===item.id)
     add(box,'small',users.length?users.map(c=>c.name).join(' · '):'Nicht zugeordnet')
   }
   if(kind==='box'&&!item.archived)add(box,'a','NFC-Link zur Beute').href='/feld/#'+item.id
   if(item.notes)add(box,'p',item.notes)
   if(item.archived)continue
   const bar=add(box,'div','','methods')
   btn(bar,'Bearbeiten',()=>form('edit',item))
   if(kind==='colony'){
     btn(bar,'Zuordnung ändern',()=>form('move',item))
     btn(bar,'Abgang',()=>form('end',item))
   }else btn(bar,'Archivieren',()=>{if(confirm(item.name+' archivieren?'))save({action:'archive',kind,id:item.id,version:item.version})})
 }
}
