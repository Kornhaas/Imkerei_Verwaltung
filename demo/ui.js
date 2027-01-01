const symbols={
 bee:'M9 8a3 3 0 1 1 6 0a3 3 0 1 1-6 0M11 5Q10 2 8 2M13 5Q14 2 16 2M9 9C-2 2 0 17 6 13L9 10M15 9C26 2 24 17 18 13L15 10M10 10Q5 17 12 22Q19 17 14 10M9 14H15M9 17H15',
 hive:'M3 21v-6q0-2 2-2h14q2 0 2 2v6H3ZM5 13V9q0-2 2-2h10q2 0 2 2v4M7 7V5q0-2 2-2h6q2 0 2 2v2M10 21v-2a2 2 0 0 1 4 0v2M5 10h14',
 check:'M9 5H5v17h14V5h-4M9 3h6v4H9zM8 14l3 3 5-6',
 book:'M4 5q0-2 3-2h13v18H7q-3 0-3-3zM4 18q0-2 3-2h13M12 6v7M8.5 9.5h7',
 jar:'M6 3h12v3H6zM7 6C7 9 4 9 4 12v5q0 4 4 4h8q4 0 4-4v-5c0-3-3-3-3-6M4 12h16M4 17h16',
 house:'M2 10l10-8 10 8M4 9v12h16V9M10 21v-7h4v7',
 calendar:'M6 5H4q-1 0-1 2v12q0 2 2 2h14q2 0 2-2V7q0-2-2-2H6M7 2v5M17 2v5M3 10h18M8 14h.2M12 14h.2M16 14h.2M8 17h.2M12 17h.2',
 temp:'M9 13V5a3 3 0 0 1 6 0v8a5 5 0 1 1-6 0M12 9v8m0-1a1 1 0 1 0 .1 0',
 flower:'M9 8C7 0 17 0 15 8C22 3 25 14 17 13C24 19 14 24 12 16C10 24 0 19 7 13C-1 14 2 3 9 8ZM9 12a3 3 0 1 0 6 0a3 3 0 1 0-6 0',
 pc:'M4 17V4h16v13zM2 20h20',plus:'M4 12h16M12 4v16',
 crown:'M3 6l5 5 4-7 4 7 5-5-2 11H5zM5 21h14'
}
function icon(name){
 return '<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="'+symbols[name]+'"/></svg>'
}
const routes=['stand','durchsicht','honigbuch','bestandsbuch','haus','planer','stamm']
function navigate(p,create=false,start){
 if(p===1)activity=0
 const hash='#'+routes[p]
 if(location.hash!==hash)history.pushState(null,'',hash)
 show(p,create,start)
}
function route(){
 const key=location.hash.slice(1)
 activity=key==='stockkarte'?3:0
 show(key==='stockkarte'?1:key==='stamm'&&!connected?0:Math.max(0,routes.indexOf(key)))
}
function renderNav(p){
 const names=['hive','check','jar','book','house','calendar','crown']
 document.title=pages[p]+' · Standbuch'
 document.querySelector('nav').innerHTML=(connected?[0,1,5,2,3,4,6]:[0,1,5,2,3,4]).map(i=>`<button onclick="navigate(${i})" ${p===i?'aria-current="page"':''} aria-label="${pages[i]}">${icon(names[i])}<span>${pages[i]}</span><em>${['Stand','Völker','Honig','Bestand','Laden','Planer','Daten'][i]}</em></button>`).join('')
 window.scrollTo(0,0)
}
const weights=[[41.2,41.6,41.4,42,42.4,42.2,42.8],[36,35.9,36.4,36.1,36.8,37.3,37.1],[43,43.2,44,44.1,44.6,45,45.9],[]]
function kg(x){return x.toFixed(1).replace('.',',')+' kg'}
function chart(data){
 if(!data.length)return '<p>Für dieses Volk ist noch keine Waage zugeordnet.</p>'
 const low=Math.floor(Math.min(...data)),high=low+Math.ceil((Math.max(...data)-low+0.1)/2)*2
 const ys=data.map(n=>100-100*(n-low)/(high-low))
 const points=ys.map((y,i)=>i*100+','+y).join(' ')
 return `<div class="plot">
 ${Array.from({length:5},(_,i)=>'<div class="axis" style="top:'+i*25+'%"><span>'+kg(high-i*(high-low)/4)+'</span></div>').join('')}
 <svg aria-hidden="true" preserveAspectRatio="none" viewBox="0 0 600 100"><defs><linearGradient id="fill" x2="0" y2="1"><stop stop-color="#98d7a4" stop-opacity=".65"/><stop offset="1" stop-color="#f8fff8" stop-opacity=".2"/></linearGradient></defs>
 <polygon points="0,100 ${points} 600,100" fill="url(#fill)"/>
 <polyline points="${points}" stroke="#0a7837" stroke-width="3" vector-effect="non-scaling-stroke" fill="none"/></svg>
 ${data.map((v,i)=>`<div class="day" style="left:${100*i/6}%"><span>${i===6?'Heute':new Date(Date.now()-(6-i)*86400000).toLocaleDateString('de-DE',{weekday:'short'})}</span>
 <button style="top:${ys[i]}%" aria-label="${i===6?'Heute':i===5?'Gestern':(6-i)+' Tage zurück'}, ${kg(v)}" data-value="${kg(v)}"></button></div>`).join('')}</div>`
}
function dashboard(){
 view.innerHTML=`<div class="row heading"><h1>Bienenstand</h1><button onclick="navigate(1)">${icon('plus')} Durchsicht</button></div>
 <div class="grid">${colonyIndices().map(i=>{const a=weights[i]||[];return `<button class="card" aria-pressed="${i===hive}" onclick="selectHive(${i})">
 ${icon('hive')}<span>${volk(i)}</span><strong>${a.length?kg(a[6]):'—'}</strong>
 <small>${a.length?((a[6]>a[5]?'+':'')+kg(a[6]-a[5])+' / Tag'):'Ohne Messwert'}</small></button>`}).join('')}</div>
 <div class="overview"><section id="weight"></section>
 <section class="todo"><h2>${icon('calendar')} Aufgaben</h2><div id="next"></div><button onclick="navigate(5,true)">Maßnahme planen</button></section></div>
 <div class="facts"><section><h2>${icon('temp')} Klima · Stock 3</h2><b>28,4 °C</b><b>62 %</b></section>
 <section><h2>${icon('flower')} Trachtbeobachtung</h2><b>Apfelblüte</b></section></div>`
 if(connected){
   const cards=view.querySelectorAll('.card')
   colonyIndices().forEach((i,j)=>{
     const c=assets('colony').find(c=>c.number===i+1)
     if(c.name!==volk(i))cards[j].querySelector('span').textContent=volk(i)+' · '+c.name
   })
   if(!cards.length){
     view.querySelector('.grid').innerHTML='<button onclick="navigate(6)">+ Erstes Volk anlegen</button>'
     view.querySelector('.heading button').hidden=true
     view.querySelector('.todo>button').hidden=true
   }
 }
 selectHive(hive)
 const next=document.querySelector('#next')
 try{
   const open=tasks().filter(t=>!t.done&&t.due)
   if(!open.length)next.innerHTML=icon('calendar')+'Keine Aufgaben geplant.'
   for(const t of open.slice(0,2)){
     const b=document.createElement('button')
     b.className='muted'
     b.textContent=taskStatus(t)+' · '+prettyDay(t.due)+' · '+volk(t.hive)+'\n'+t.task
     b.onclick=()=>navigate(5)
     next.append(b)
   }
 }catch{next.textContent='Aufgaben nicht lesbar.'}
}
function selectHive(i){
 hive=i
 view.querySelectorAll('.card').forEach((el,j)=>el.setAttribute('aria-pressed',String(colonyIndices()[j]===i)))
 document.querySelector('#weight').innerHTML=colonyIndices().length?'<h2>Stockgewicht · '+volk(i)+'</h2>'+chart(weights[i]||[]):'Lege dein erstes Volk unter Stammdaten an.'
}
