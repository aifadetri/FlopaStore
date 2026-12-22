// The same ARM64 kernel and 8-byte FlipCTL frame protocol as FlopaLab.
// The image includes Python, Slint, headless Sway and FlipCTL 24 at build time.
import {createKernel, bundledBoot, openDataDisk} from './lite/vendor/web.mjs'
const send=(type,props={})=>postMessage({type,...props})
const phase=text=>send('phase',{text})
const fail=e=>send('error',{text:e.message||String(e)})
const remote='http://localhost:8899/'
let vm, launched=false, inputs=Promise.resolve()
async function checked(url,sha){
 const res=await fetch(url)
 if(!res.ok)throw Error('Preview file unavailable ('+res.status+')')
 const data=new Uint8Array(await res.arrayBuffer())
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),x=>x.toString(16).padStart(2,'0')).join('')
 if(sha!==hash)throw Error('Download checksum mismatch')
 return data
}
async function image(){
 const {size,page,perChunk,chunks,lookup,preload=0}=await (await fetch('./lite/root.json')).json()
 const cache=new Map()
 let next=0,loaded=0
 function load(i){
  if(!cache.has(i)){
   const read=()=>checked('./lite/'+chunks[i]+'.bin',chunks[i])
   cache.set(i,read().catch(async()=>{
    await new Promise(resolve=>setTimeout(resolve,500))
    return read()
   }).then(data=>{
    if(i<preload)send('progress',{loaded:++loaded,total:preload})
    return data
   }))
  }
  return cache.get(i)
 }
 // Pipeline the blocks used by every app. The rest are demand-paged.
 async function warm(){
  while(next<preload)await load(next++)
 }
 for(let i=0;i<5;i++)warm().catch(fail)
 return {size,blockSize:512,readOnly:true,flags:1,async read(offset,views){
  for(const view of views){
   for(let p=0;p<view.length;){
    const physical=lookup[Math.floor(offset/page)]
    const data=await load(Math.floor(physical/perChunk))
    const start=(physical%perChunk)*page+offset%page
    const n=Math.min(view.length-p,page-offset%page,data.length-start)
    if(n<=0)throw Error('Invalid image offset')
    view.set(data.subarray(start,start+n),p)
    offset+=n;p+=n
   }
  }
 },write(){throw Error('Read-only image')}}
}
async function run(command,input){
 const r=await vm.exec('/bin/sh',['-ec',command],{user:'root',timeout:120000,input})
 if(r.exitCode!==0)throw Error(r.stderr||'Guest initialization failed')
 return r.stdout
}
async function frames(){
 const response=await vm.fetch(remote+'stream')
 if(!response.ok)throw Error('Display unavailable')
 const reader=response.body.getReader()
 let pending=new Uint8Array()
 for(;;){
  const {done,value}=await reader.read()
  if(done)throw Error('Display closed')
  const buf=new Uint8Array(pending.length+value.length)
  buf.set(pending);buf.set(value,pending.length)
  pending=buf
  while(pending.length>=8){
   const h=new DataView(pending.buffer,pending.byteOffset)
   const x=h.getUint16(0,true),y=h.getUint16(2,true),w=h.getUint16(4,true),height=h.getUint16(6,true)
   const n=w*height
   if(n>256*144)throw Error('Unexpected screen size')
   if(pending.length<n+8)break
   if(n)send('frame',{pixels:pending.slice(8,n+8),x,y,w,height})
   pending=pending.subarray(n+8)
  }
 }
}
async function boot(app){
 if(typeof WebAssembly.Suspending!=='function')throw Error('Use desktop Chrome or Edge with WebAssembly JSPI.')
 phase('Loading FlopaLab')
 const [kernel,distro,script]=await Promise.all([
  WebAssembly.compileStreaming(fetch('./lite/vendor/unkernel.wasm')),image(),checked(app.file,app.sha256)])
 const data=await openDataDisk({name:'flopastore-preview',mode:'snapshot',snapshotLimit:-1,template:bundledBoot(kernel).datadisk})
 phase('Starting Linux')
 vm=await createKernel({kernel,distro,disks:[data],memoryMiB:512,jit:true})
 vm.own([data])

 await run('mkdir -p /home/user/Apps /run/flipctl-web; cat >/home/user/Apps/preview.fap.py; chown -R user:user /home/user/Apps /run/flipctl-web; chmod 700 /run/flipctl-web',script)
 // A documentation-only address on guest loopback lets flopaDrop bind a
 // private server. No network backend or forwarded port reaches the host.
 if(app.id==='flopadrop')await run('ip addr add 192.0.2.2/24 dev lo')
 phase('Starting FlipCTL 24')
 await run('until test -S /run/flipctl-web/flipctl.sock; do sleep .05; done')
 phase('Opening '+app.name)
 const reply=await vm.exec('/usr/bin/env',['HOME=/home/user','XDG_RUNTIME_DIR=/run/flipctl-web','/usr/bin/flipctl','open','/home/user/Apps/preview.fap.py'],{user:'user'})
 if(reply.exitCode)throw Error(reply.stderr||'Could not open this app')
 phase('Drawing the first frame')
 await run("until grep -q 'wl: first frame has' /tmp/flipctl.log; do sleep .10; done")
 launched=true
 await frames()
}
self.onmessage=({data})=>{
 if(data.type==='start')boot(data.app).catch(fail)
 if(data.type==='key'&&launched){
  const {key,down}=data
  inputs=inputs.then(async()=>{
   const r=await vm.fetch(remote+'input',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key,down})})
   await r.text()
   // The leftmost soft key exits all current single-app previews.
   if(key==='esc'&&!down)send('closed')
  }).catch(fail)
 }
}
