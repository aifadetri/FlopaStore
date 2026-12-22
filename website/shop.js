const $=s=>document.querySelector(s)
const repo='https://github.com/aifadetri/FlopaStore'
const styles={
 flopadrop:['#ffac72','M7 1h2v5h3L8 10 4 6h3zM1 4h3v2H3v7h10V6h-1V4h3v11H1z'],
 pulse:['#95dfc3','M0 2h16v10H9v1h3v2H4v-2h3v-1H0ZM2 4v6h12V4Z M2 7h3V6h1V5h2v2h1v1h1V7h4v1h-3v1H8V8H7V7H6v1H2Z'],
 focus:['#ffd269','M5 0h6v2H9v1h2v1h2V3h2v2h-1v2h1v5h-1v2h-2v1h-2v1H6v-1H4v-1H2v-2H1V7h1V5h2V4h2V3h1V2H5ZM6 5v1H4v2H3v3h1v2h2v1h4v-1h2v-2h1V8h-1V6h-2V5Z M7 6h2v3h2v2H7Z'],
 dice:['#c8afff','M3 1h10v1h2v12h-2v1H3v-1H1V2h2ZM4 3v1H3v8h1v1h8v-1h1V4h-1V3ZM4 4h2v2H4ZM10 4h2v2h-2ZM7 7h2v2H7ZM4 10h2v2H4ZM10 10h2v2h-2Z'],
 lights:['#9ccfff','M1 1h4v4H1ZM6 1h4v4H6ZM11 1h4v4h-4ZM1 6h4v4H1ZM6 6h4v4H6ZM11 6h4v4h-4ZM1 11h4v4H1ZM6 11h4v4H6ZM11 11h4v4h-4ZM7 2v2h2V2ZM2 7v2h2V7ZM12 7v2h2V7ZM7 12v2h2v-2Z'],
 box:['#ffb583','M7 0h2v1h2v1h2v1h2v10h-2v1h-2v1H9v1H7v-1H5v-1H3v-1H1V3h2V2h2V1h2ZM3 6v6l4 2V8ZM9 8v6l4-2V6ZM4 4l4 2 4-2-4-2Z']
}
function node(tag,text,cls){
 const el=document.createElement(tag)
 if(text!=null)el.textContent=text
 if(cls)el.className=cls
 return el
}
function link(text,href,cls,download=false){
 const el=node('a',text,cls)
 el.href=href
 if(download)el.download=href.split('/').pop()
 return el
}
const size=a=>Math.ceil(a.size/1024)+' KB'
const getJSON=async file=>{const r=await fetch(file);if(!r.ok)throw Error(file);return r.json()}
function heading(a,full=false){
 const top=node('div',null,'top'),icon=node('div',null,'art')
 const [color,path]=styles[a.icon]||styles.box
 icon.style.background=color
 icon.innerHTML='<svg aria-hidden="true" viewBox="0 0 16 16" shape-rendering="crispEdges"><path fill="currentColor" fill-rule="evenodd" d="'+path+'"/></svg>'
 const title=node('div'),h=node(full?'h2':'h3')
 if(full)h.textContent=a.name
 else{
  const open=node('button',a.name)
  open.onclick=()=>details(a)
  h.append(open)
 }
 title.append(h,node('span',a.category+'  ·  v'+a.version,'tag'))
 top.append(icon,title)
 return top
}
const modal=$('#modal'),content=$('#content')
function show(...nodes){
 content.replaceChildren(...nodes)
 modal.showModal()
 modal.scrollTop=0
}
modal.addEventListener('click',e=>{
 if(e.target!==modal)return
 const {left,right,top,bottom}=modal.getBoundingClientRect()
 if(e.clientX<left||e.clientX>right||e.clientY<top||e.clientY>bottom)modal.close()
})
function details(a){
 const screen=node('img'),actions=node('div',null,'actions')
 screen.src='screens/'+a.id+'.png';screen.alt=a.name+' on FlipCTL'
 screen.onerror=()=>screen.remove()
 actions.append(link('Download  ↓',a.file,'btn primary',true),link('View source ↗',repo+'/tree/main/apps/'+a.id))
 show(heading(a,true),node('p',a.description),node('div','By '+a.author+' · '+size(a)+' · Apps/'+a.category,'data'),screen,
 node('strong',"What’s new in v"+a.version),node('p',a.notes),actions,node('small','Install through FlopaStore to receive updates. Only run code you trust.'))
}
function guide(){
 content.innerHTML='<h2>Install FlopaStore</h2><ol><li>Install the <a href="https://github.com/flipperdevices/flipctl-apps/tree/dev/apps/python-runtime">FlipCTL Python Runtime</a> with Slint. Download the store below.</li><li>Use flopaDrop to send it as a FlipCTL app or copy <code>FlopaStore.fap.py</code> to <code>~/Apps/Local/</code>. If upgrading from 0.1.0, replace the original file once.</li><li>Open <b>Apps → Local → FlopaStore</b>. Select Filter to choose a category. Pick an app, review it and confirm.</li></ol><img src="screens/pgames.png" alt="Games in FlopaStore"><p>Use <b>Updates</b> for new versions. Left and Right on an app page show release notes. Reopen FlopaStore after updating the client.</p><p>Verified in a virtual ARM64 flopaNX 0.12 system running FlipCTL 24. Hardware testing is pending.</p>'
 content.append(link('Download FlopaStore  ↓',$('#get').href,'btn primary',true))
 modal.showModal(); modal.scrollTop=0
}
$('#guide').onclick=guide
async function start(){
 const [catalog,store,info]=await Promise.all(['catalog.json','store.json','guide.json'].map(getJSON))
 $('#get').href=store.file
 $('#get').download='FlopaStore.fap.py'
 $('#build').textContent='v'+store.version+'   ·   '+size(store)+'   ·   Free   ·   .fap.py'
 $('#folders').textContent='Folders in Apps: '+info.folders.join(', ')+'.'
 $('#sample').textContent=JSON.stringify(info.sample,null,2)
 let active='All apps'
 const apps=catalog.apps
 function render(){
   const query=$('input').value.trim().toLowerCase()
   const filtered=apps.filter(a=>(active==='All apps'||active===a.category)&&[a.name,a.description,a.category,a.author].join(' ').toLowerCase().includes(query))
   $('#total').textContent=filtered.length
   $('#grid').replaceChildren()
   for(const a of filtered){
    const card=node('article',null,'card'),foot=node('div',null,'foot')
    foot.append(node('span','Details ↗','arrow'),link('↓  '+size(a),a.file,null,true))
    foot.lastChild.setAttribute('aria-label','Download '+a.name)
    card.append(heading(a),node('p',a.description),foot)
    $('#grid').append(card)
   }
   if(!filtered.length)$('#grid').append(node('p','No apps found. Try a different category or search term.','empty'))
   for(const b of $('#filters').children)b.setAttribute('aria-pressed',String(b.textContent===active))
 }
 for(const name of ['All apps',...new Set(apps.map(a=>a.category).sort())]){
   const btn=node('button',name);btn.onclick=()=>{active=name;render()};$('#filters').append(btn)
 }
 $('input').oninput=render
 render()
}
start().catch(()=>{$('#grid').textContent='The catalog could not be loaded. Reload the page to try again.'})
