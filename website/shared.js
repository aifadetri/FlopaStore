const $=s=>document.querySelector(s)
const repo='https://github.com/aifadetri/FlopaStore'
const styles={
 flopassh:['#ffbd63','M0 1h16v14H0zM1 3v11h14V3zM3 5h2v1h1v1h1v1h1v1H7v1H6v1H5v1H3v-2h1V9h1V8H4V7H3zM8 11h5v1H8z'],
 link:['#ffce53','M4 1h8v1h2v1h2v3h-2V5h-2V4H4v1H2v1H0V3h2V2h2ZM5 6h6v1h2v2h-2V8H5v1H3V7h2ZM6 10h4v2H6ZM7 13h2v2H7Z'],
 bluetooth:['#88dfea','M7 0h2v2h2v2h2v2h-2v2H9v1h2v2h2v2h-2v2H9v1H7v-5H5v2H3v-2h2V9h2V7H5V5H3V3h2v2h2zM9 4v2h2V4zm0 7v2h2v-2z'],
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
function artwork(a){
 const icon=node('div',null,'art')
 const [color,path]=styles[a.id]||styles[a.icon]||styles.box
 icon.style.background=color
 icon.innerHTML='<svg aria-hidden="true" viewBox="0 0 16 16" shape-rendering="crispEdges"><path fill="currentColor" fill-rule="evenodd" d="'+path+'"/></svg>'
 return icon
}
function listing(a){
 const nx=a.platform==='flopaNX'
 const card=node('article',null,nx?'card nx-card':'card')
 const body=link('', 'apps/'+a.id+'/', 'cardlink')
 const top=node('div',null,'top')
 const title=node('div')
 title.append(node('h3',a.name),node('span',a.category+'  ·  v'+a.version,'tag'))
 top.append(artwork(a),title)
 body.append(top,node('p',a.description),node('span',nx?'Switch only  →':'View & try  →','foot'))
 const download=link('↓  '+size(a),a.file,'quick',true)
 download.setAttribute('aria-label','Download '+a.name)
 card.append(body,download)
 return card
}
