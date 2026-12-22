const {chromium}=require(require.resolve('playwright-core',{paths:[process.cwd(),__dirname+'/../../../work/browser-qa']}))
const base=process.env.STORE_URL||'http://127.0.0.1:8734/'
;(async()=>{
 const b=await chromium.launch({channel:'chrome',headless:true})
 const width=+process.argv[2]||1390
 const p=await b.newPage({viewport:{width,height:width<550?844:970}})
 const errors=[]
 p.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(0,200))})
 p.on('pageerror',e=>{errors.push(e.message);console.log('error',e.message)})
 p.on('response',r=>{if(!r.ok()&&r.status()!==304)console.log(r.status(),r.url())})
 let loaded=0
 p.on('request',r=>{if(r.url().endsWith('.bin'))loaded++})
 const snap=async label=>{await p.evaluate(()=>document.fonts.ready);await p.screenshot({path:'dist/lite/'+width+label+'.png'})}
 try{
 await p.goto(base+'#apps')
 await p.waitForSelector('.card',{timeout:20000})
 const count=await p.locator('.card').count()
 if(count!==5)throw Error('catalog count '+count)
 await p.getByRole('button',{name:'Games',exact:true}).click()
 await p.locator('.card').first().scrollIntoViewIfNeeded()
 const card=p.locator('.cardlink').first(),box=await card.boundingBox()
 for(const dy of [5,box.height-2,box.height/2,box.height-4]){
  await p.mouse.move(box.x+20,box.y+dy)
  await p.waitForTimeout(140)
  if((await card.boundingBox()).y!==box.y)throw Error('hover jumps')
 }
 await snap('catalog')
 await card.click({position:{x:26,y:box.height-24}})
 await p.waitForSelector('.device')
 await snap('page')
 console.log(p.url())
 await p.goBack()
 await p.waitForSelector('.card')
 if(await p.locator('.card').count()!==2)throw Error('Filter lost on Back')
 for(const id of process.argv.slice(3)){
  loaded=0
  await p.goto(base+'apps/'+id+'/')
  if(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error('overflow')
  await p.locator('#play').click()
  await p.waitForSelector('.device[data-state=live],.device[data-state=error]',{timeout:155000})
  const time=await p.locator('.device').getAttribute('data-boot-ms')
  if(!time)throw Error(id+' failed: '+await p.locator('#stage').textContent())
  const frame=()=>p.locator('canvas').evaluate(c=>c.toDataURL())
  const before=await frame()
  await p.keyboard.press('ArrowUp')
  await p.waitForTimeout(120)
  await p.locator('[data-key=ok]').click()
  await p.waitForTimeout(1280)
  const after=await frame()
  console.log(id,time,'ms',loaded,'chunks',before!==after?'changed':'unchanged')
  await snap(id)
  const row=p.locator('.softkeys button')
  const layout=await row.evaluateAll(nodes=>nodes.map(n=>n.dataset.key).join(','))
  if(layout!=='esc,view,power,edit,run')throw Error('Incorrect button order')
  if(id==='lights'){
   await row.last().click()
   await p.waitForTimeout(380)
   if(after===await frame())throw Error('Run did not start a new board')
   await row.first().click()
  }else if(id==='dice')await p.keyboard.press('z')
  else await p.locator('#stop').click()
  await p.waitForSelector('#play',{timeout:2000})
 }
 if(errors.length)throw Error(errors.join(' / '))
 }finally{await b.close()}
})()
