const connected=!!document.querySelector('#session')
let state={entries:[],tasks:[]}
const kinds=['inspection','harvest','treatment','profile']
let pending=null
async function api(url,data){
 const response=await fetch(url,data?{
   method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':document.querySelector('#session input').value},body:JSON.stringify(data)
 }:{cache:'no-store'})
 if(!response.ok || response.redirected)throw Error(response.status===409?'Datenstand geändert. Bitte neu laden.':response.status===400?'Eingaben prüfen.': 'Server oder Anmeldung prüfen.')
 return response.json()
}
async function refresh(){
 state=await api('/api/state/')
 state.stock=await api('/api/stock/')
 state.sensors=(await api('/api/sensors/')).sensors
 for(const i of colonyIndices())drafts[i]??={}
 if(!colonyIndices().includes(hive))hive=colonyIndices()[0]??0
 logs.slice(0,4).forEach(list=>list.length=0)
 for(const entry of state.entries){
   const {kind,hive,date,values}=entry
   const label=activities[kinds.indexOf(kind)]||({biotech:'Biotechnisch',plan:'Maßnahme',honey:'Honigbuch',medicine:'Bestandsbuch'})[kind]
   const detail=kind==='plan'?values.method:Object.entries(values).map(([k,v])=>k+': '+v).join(' · ')
   const msg=volk(hive-1)+' · '+prettyDay(date)+' · '+label+' · '+detail+' · '+placementText(assets('colony').find(c=>c.id===entry.colony_id)?.history.find(h=>h.id===entry.placement_id))
   if(!['honey','medicine'].includes(kind))logs[1].push(msg)
   if(['honey','harvest'].includes(kind))logs[2].push(msg)
   if(['medicine','treatment'].includes(kind))logs[3].push(msg)
 }
}
async function persist(kind,index,date,values){
 const colony=assets('colony').find(c=>c.number===index+1)
 if(!colony){alert('Bitte zuerst ein Volk auswählen.');return false}
 const data={kind,hive:index+1,date,values,expected:{id:colony.id,version:colony.version}}
 const body=JSON.stringify(data)
 if(pending&&pending.body!==body){
   alert('Vorheriges Speichern nicht bestätigt. Bitte erst den Stand neu laden oder dieselbe Eingabe wiederholen.')
   return false
 }
 pending??={body,id:crypto.randomUUID()}
 if(view.inert)return false
 view.inert=true
 try{
   await api('/api/entries/',{...data,id:pending.id})
   await refresh()
   pending=null
   return true
 }catch(error){
   if(error.message==='Eingaben prüfen.')pending=null
   alert('Speicherung nicht bestätigt. '+error.message)
   return false
 }finally{view.inert=false}
}
async function boot(){
 if(connected){
   const production=document.querySelector('#session').dataset.mode==='production'
   document.querySelector('.demo small').textContent=production?'PostgreSQL · Privat':'PostgreSQL · Testbetrieb'
   document.querySelector('.mobileDemo').textContent=production?'Standbuch · Privat':'Testbetrieb · Sensordaten'
   document.querySelector('.demo strong').textContent='Standbuch Server'
   document.querySelector('.notice').textContent=production?'Nachweise regelmäßig exportieren und unabhängig sichern.':'Testsystem · Keine automatische Produktionsfreigabe. Keine amtlichen Nachweise.'
   try{await refresh()}catch{view.textContent='Serverdaten nicht verfügbar. Bitte neu anmelden.';return}
 }
 window.addEventListener('popstate',route)
 route()
}
