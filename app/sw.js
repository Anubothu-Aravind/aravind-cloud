const cacheName='aravind-desk-v0967-1'
const files=['/desk/','/desk/app.webmanifest','/desk/192.png','/desk/512.png']
self.addEventListener('install',e=>e.waitUntil((async()=>{const c=await caches.open(cacheName);await c.addAll(files);await self.skipWaiting()})()))
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(const k of await caches.keys())if(k.startsWith('aravind-desk-')&&k!==cacheName)await caches.delete(k);await self.clients.claim()})()))
self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url)
 if(u.origin!==self.location.origin||e.request.method!=='GET'||!files.includes(u.pathname))return
 e.respondWith((async()=>{let c=await caches.open(cacheName);if(u.pathname==='/desk/'&&e.request.mode==='navigate'){
 try{
  const res=await fetch(e.request,{cache:'no-store',signal:AbortSignal.timeout(4200)})
  if(res.status===401||res.status===403)return res
  if(res.ok&&res.headers.get('Content-Type')?.includes('text/html'))return res
 }catch{}
}
return (await c.match(u.pathname))||fetch(e.request)})())
})


self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url)
 if(u.origin!==location.origin||u.pathname!=='/desk/receive'||e.request.method!=='POST')return
 e.respondWith((async()=>{
  try{
   if(Number(e.request.headers.get('content-length'))>65*1024**2)throw Error()
   const form=await e.request.formData(),files=form.getAll('files').filter(x=>x instanceof File)
   if(files.reduce((n,x)=>n+x.size,0)>64*1024**2)throw Error()
   const cache=await caches.open('cloud-inbox93')
   for(const key of await cache.keys()){
    const previous=await cache.match(key)
    if(previous&&Date.now()-Number(previous.headers.get('created'))>86400000)await cache.delete(key)
   }
   if((await cache.keys()).length>=8)throw Error()
   const names=files.map(x=>x.name).join(', ')||'Shared text or link'
   await cache.put('/desk/inbox/'+crypto.randomUUID(),new Response(form,{headers:{created:String(Date.now()),names:encodeURIComponent(names.slice(0,240))}}))
   return Response.redirect(location.origin+'/desk/#files',303)
  }catch{return new Response('Could not receive this share. Open Files and use Upload for large files.',{status:413,headers:{'Content-Type':'text/plain'}})}
 })())
})

