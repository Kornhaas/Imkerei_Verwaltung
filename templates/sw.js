const bucket='standbuch-field-v1'
const files=['/feld/','/assets/field.js','/assets/app.css','/assets/stock.css','/assets/standbuch.webmanifest','/assets/bee.svg']
self.addEventListener('install',event=>event.waitUntil(caches.open(bucket).then(cache=>cache.addAll(files))))
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()))
self.addEventListener('fetch',event=>{
 const url=new URL(event.request.url)
 if(event.request.method==='GET'&&url.origin===self.location.origin&&files.includes(url.pathname)&&!url.search){
   event.respondWith(caches.open(bucket).then(async cache=>{
     try{
       const res=await fetch(event.request)
       if(res.ok&&!res.redirected)await cache.put(event.request,res.clone())
       return res
     }catch{return (await cache.match(event.request))||Response.error()}
   }))
 }
})
