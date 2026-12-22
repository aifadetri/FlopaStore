const {id,source,hash}=document.body.dataset
const app={id,name:$('h1').textContent,file:source,sha256:hash}
function setupPlayer(){
const device=$('.device'),canvas=$('canvas'),ctx=canvas.getContext('2d',{alpha:false})
const keys=[...document.querySelectorAll('[data-key]')]
const held=new Set()
const shortcuts={ArrowLeft:'left',ArrowRight:'right',ArrowUp:'up',ArrowDown:'down',Enter:'ok',z:'esc',x:'view',c:'power',v:'edit',b:'run'}
const play=$('#play'),stopButton=$('#stop'),restart=$('#restart')
let worker,deadline
const levels=['Loading FlopaLab','Starting Linux','Starting FlipCTL 24','Opening '+app.name,'Drawing the first frame']
const palette=Uint32Array.from({length:256},(_,i)=>0xff000000|(Math.round(0.55*i)<<8)|i)
function state(value,label){
 device.dataset.state=value
 $('#state').textContent=label
 play.hidden=!['idle','error'].includes(value)
 $('#progress').hidden=!['error','loading'].includes(value)
 $('.overlay').hidden=value==='live'
 canvas.hidden=value!=='live'
 for(const key of keys)key.disabled=value!=='live'
 stopButton.disabled=!worker
 restart.disabled=value!=='live'
}
function stop(message){
 clearTimeout(deadline)
 worker?.terminate()
 worker=null
 held.clear()
 for(const el of keys)el.classList.remove('pressed')
 $('#stage').textContent=message||''
 play.textContent=message?'↻  Retry':'▶  Try app'
 state(message?'error':'idle',message?'Unavailable':'Preview')
}
function start(){
 stop()
 if(typeof WebAssembly.Suspending!=='function'){
  stop('Use a recent desktop version of Chrome or Edge with WebAssembly JSPI.')
  return
 }
 const startTime=performance.now()
 let progress=0
 delete device.dataset.bootMs
 $('#stage').textContent=levels[0]
 $('.meter div').style.width='6%'
 const session=new Worker(new URL('runner.js',document.baseURI),{type:'module'})
 worker=session
 state('loading','Starting…')
 deadline=setTimeout(()=>stop('Startup timed out. Check the connection and try again.'),150000)
 session.onerror=()=>{if(worker===session)stop('The FlopaLab runtime could not load.')}
 session.onmessage=({data:d})=>{
  if(worker!==session)return
  if(d.type==='progress'&&device.dataset.state==='loading'){
   progress=Math.max(progress,8+Math.round(55*d.loaded/d.total))
   $('.meter div').style.width=progress+'%'
   if(d.loaded<d.total)$('#stage').textContent='Loading FlopaLab · '+d.loaded+' / '+d.total+' MiB'
   else $('#stage').textContent='Starting FlopaLab'
  }
  if(d.type==='phase'){
   $('#stage').textContent=d.text
   progress=Math.max(progress,[8,28,65,75,88][levels.indexOf(d.text)])
   $('.meter div').style.width=progress+'%'
  }
  if(d.type==='error')stop(d.text)
  if(d.type==='closed')stop()
  if(d.type!=='frame')return
  const image=ctx.createImageData(d.w,d.height),rgba=new Uint32Array(image.data.buffer)
  for(let i=0;i<d.pixels.length;i++)rgba[i]=palette[d.pixels[i]]
  ctx.putImageData(image,d.x,d.y)
  if(device.dataset.state!=='live'){
   clearTimeout(deadline)
   device.dataset.bootMs=Math.round(performance.now()-startTime)
   state('live','Live  ·  FlipCTL 24')
   canvas.focus({preventScroll:true})
  }
 }
 session.postMessage({type:'start',app})
}
function send(key,down){
 if(!worker||device.dataset.state!=='live'||down===held.has(key))return
 if(down)held.add(key)
 else held.delete(key)
 keys.find(el=>el.dataset.key===key)?.classList.toggle('pressed',down)
 worker.postMessage({type:'key',key,down})
}
for(const button of keys){
 const key=button.dataset.key
 button.addEventListener('pointerdown',e=>{
  if(e.button!==0)return
  e.preventDefault()
  button.setPointerCapture(e.pointerId)
  canvas.focus({preventScroll:true})
  send(key,true)
 })
 for(const event of ['pointerup','pointercancel','lostpointercapture'])button.addEventListener(event,()=>send(key,false))
 button.addEventListener('click',e=>{
  if(!e.detail&&!e.pointerType){
   send(key,true);send(key,false)
  }
 })
}
for(const event of ['keydown','keyup'])window.addEventListener(event,e=>{
 if(!worker||e.metaKey||e.altKey||e.ctrlKey)return
 if(e.key==='Escape'){e.preventDefault();stop();return}
 const key=shortcuts[e.key.length===1?e.key.toLowerCase():e.key]
 if(!key||device.dataset.state!=='live')return
 if(event==='keydown'&&e.key==='Enter'&&e.target.closest?.('button,a,summary'))return
 e.preventDefault()
 if(!e.repeat)send(key,event==='keydown')
})
window.addEventListener('blur',()=>{for(const key of held)send(key,false)})
window.addEventListener('pagehide',()=>stop())
play.onclick=start
stopButton.onclick=()=>stop()
restart.onclick=start
stop()
}
const switchOnly=document.body.dataset.platform==='flopaNX'
if(!switchOnly)setupPlayer()
$('#share').onclick=async()=>{
 const url=new URL(location.href);url.search='';url.hash=''
 try{
  await navigator.clipboard.writeText(url.href)
  $('#share').textContent='Copied!'
  setTimeout(()=>$('#share').textContent='Copy link',1400)
 }catch{window.prompt('Copy this link',url.href)}
}
if(document.referrer){
 const prev=new URL(document.referrer)
 if(prev.origin===location.origin&&prev.pathname===new URL(document.baseURI).pathname){
  prev.hash='apps'
  $('#return').href=prev.href
 }
}
getJSON(switchOnly?'flopanx.json':'catalog.json').then(({apps})=>{
 const row=apps.find(a=>a.id===id)
 $('#cover').append(artwork(row))
 const others=apps.filter(a=>a.id!==id)
 others.sort((a,b)=>Number(b.category===row.category)-Number(a.category===row.category))
 for(const other of others.slice(0,3))$('#grid').append(listing(other))
}).catch(()=>{$('#also').hidden=true})
