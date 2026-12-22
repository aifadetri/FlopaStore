const modal=$('#modal'),content=$('#content')
modal.addEventListener('click',e=>{
 if(e.target!==modal)return
 const {left,right,top,bottom}=modal.getBoundingClientRect()
 if(e.clientX<left||e.clientX>right||e.clientY<top||e.clientY>bottom)modal.close()
})
function guide(){
 content.innerHTML='<h2>Install FlopaStore</h2><ol><li>Install the <a href="https://github.com/flipperdevices/flipctl-apps/tree/dev/apps/python-runtime">FlipCTL Python Runtime</a> with Slint. Download the store below.</li><li>Use flopaDrop to send it as a FlipCTL app or copy <code>FlopaStore.fap.py</code> to <code>~/Apps/Local/</code>. If upgrading from 0.1.0, replace the original file once.</li><li>Open <b>Apps → Local → FlopaStore</b>. Select Filter to choose a category. Pick an app, review it and confirm.</li></ol><img src="screens/pgames.png" alt="Games in FlopaStore"><p>Use <b>Updates</b> for new versions. Left and Right on an app page show release notes. Reopen FlopaStore after updating the client.</p><p>Tested with FlipCTL 24 on virtual ARM64 flopaNX 0.12 and 0.13 systems. Hardware testing is pending.</p>'
 content.append(link('Download FlopaStore  ↓',$('#get').href,'btn primary',true))
 modal.showModal(); modal.scrollTop=0
}
$('#guide').onclick=guide
async function start(){
 const [catalog,store,info]=await Promise.all([
   getJSON('flopanx.json').catch(()=>getJSON('catalog.json')),getJSON('store.json'),getJSON('guide.json')
 ])
 $('#get').href=store.file
 $('#get').download='FlopaStore.fap.py'
 $('#build').textContent='v'+store.version+'   ·   '+size(store)+'   ·   Free   ·   .fap.py'
 $('#folders').textContent='Folders in Apps: '+info.folders.join(', ')+'.'
 $('#sample').textContent=JSON.stringify(info.sample,null,2)
 const saved=new URLSearchParams(location.search)
 const nxApps=catalog.apps.filter(a=>a.platform==='flopaNX')
 const apps=catalog.apps.filter(a=>!a.platform||a.platform==='all')
 const nxLabel='Switch only'
 let active=saved.get('platform')==='flopaNX'&&nxApps.length?nxLabel:apps.some(a=>a.category===saved.get('category'))?saved.get('category'):'All apps'
 $('input').value=saved.get('q')||''
 function render(){
   const query=$('input').value.trim().toLowerCase()
   const here=new URL(location.href)
   const nx=active===nxLabel
   $('.nx-intro').hidden=!nx
   if(nx)here.searchParams.set('platform','flopaNX')
   else here.searchParams.delete('platform')
   if(nx||active==='All apps')here.searchParams.delete('category')
   else here.searchParams.set('category',active)
   if(query)here.searchParams.set('q',$('input').value)
   else here.searchParams.delete('q')
   if(here.href!==location.href)history.replaceState(null,'',here)
   const filtered=(nx?nxApps:apps).filter(a=>(nx||active==='All apps'||active===a.category)&&[a.name,a.description,a.category,a.author].join(' ').toLowerCase().includes(query))
   $('#total').textContent=filtered.length
   $('#grid').replaceChildren()
   for(const a of filtered)$('#grid').append(listing(a))
   if(!filtered.length)$('#grid').append(node('p','No apps found. Try a different category or search term.','empty'))
   for(const b of $('#filters').children)b.setAttribute('aria-pressed',String(b.textContent===active))
 }
 for(const name of ['All apps',...new Set(apps.map(a=>a.category).sort()),...(nxApps.length?[nxLabel]:[])]){
   const btn=node('button',name);if(name===nxLabel)btn.className='nx-filter';btn.onclick=()=>{active=name;render()};$('#filters').append(btn)
 }
 $('input').oninput=render
 render()
}
start().catch(()=>{$('#grid').textContent='The catalog could not be loaded. Reload the page to try again.'})
