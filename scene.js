// Night shift. Draw in whole pixels, including the sign type.
const canvas = document.querySelector('#street'), c = canvas.getContext('2d')
const ink='#20182e', orange='#ff722b', gold='#ffbd51', cream='#fff2b0', lilac='#685185', brick='#af4847'
const box=(x,y,w,h,color)=>{c.fillStyle=color;c.fillRect(x,y,w,h)}
function line(x,y,xx,yy,color){
  let n=Math.max(Math.abs(xx-x),Math.abs(yy-y))
  for(let i=0;i<=n;i++)box(Math.round(x+(xx-x)*i/n),Math.round(y+(yy-y)*i/n),1,1,color)
}
function light(x,y,col){box(x,y-2,1,5,col);box(x-2,y,5,1,col)}
const glyphs={A:[14,17,17,31,17,17,17],P:[30,17,17,30,16,16,16],S:[15,16,16,14,1,1,30],O:[14,17,17,17,17,17,14],E:[31,16,16,30,16,16,31],N:[17,25,25,21,19,19,17]}
function text(word,x,y,sz,color){
  for(const char of word){
    glyphs[char].forEach((bits,j)=>{for(let i=0;i<5;i++)if(bits & (16>>i)) box(x+i*sz,y+j*sz,sz,sz,color)})
    x+=sz*6
  }
}
function draw(t){
 let seed=4
 const rand=n=>{seed=seed*16807%2147483647;return seed%n}
 const grad=c.createLinearGradient(0,0,0,127)
 ;['#221d39','#40325b','#825071','#e97762','#ffc464'].forEach((v,i)=>grad.addColorStop(i/4,v))
 box(0,0,360,152,grad)
 for(let i=0;i<82;i++){
    let x=rand(360),y=rand(74)
    box(x,y,1,1,(t+i)%11<4?cream:'#b89abb')
 }
 for(let [x,y] of [[97,26],[197,10],[310,21],[127,45],[230,17],[72,59]]) light(x,y,t%16<11?cream:'#dca2aa')
 // setting sun
 for(let y=-26;y<=26;y++){
    let w=Math.floor(Math.sqrt(26*26-y*y))
    if(y<4||y%5>0)box(150-w,74+y,w*2+1,1,y<2?'#ffcd72':'#ffa256')
 }
 for(let i=0;i<19;i++){
    let x=(rand(375)+Math.floor(t/12))%375-33,y=42+rand(52),w=12+rand(37)
    box(x,y,w,1,'#ffb27b');box(x+6,y-2,w/2|0,2,'#d47777')
 }
 for(let layer=0;layer<2;layer++){
    let shade=layer?'#473453':'#895174'
    for(let x=0;x<360;){
      let w=6+rand(13),y=88+rand(27)+layer*11
      box(x,y,w,130-y,shade)
      box(x+1,y-3,4,3,shade)
      if(rand(4)==1)box(x+3,y-12,1,12,shade)
      for(let j=x+2;j<x+w-1;j+=4)for(let k=y+3;k<122;k+=6)if(rand(4)==1)box(j,k,2,2,rand(3)?'#da8070':gold)
      x+=w+1
    }
 }
 for(const [x,y] of [[115,66],[323,44]]){
    box(x,y,3,134-y,ink);box(x-6,y+5,16,2,ink);box(x-5,y+11,14,1,ink)
    for(let i=-5;i<10;i+=6)box(x+i,y+2,2,4,ink)
    for(let i=-90;i<78;i++) for(let dy of [4,10])box(x+i,y+dy+Math.round(0.009*Math.abs(i)*(90-Math.abs(i))),1,1,ink)
 }
 box(0,130,360,22,ink)
 box(0,132,360,3,'#57405c')
 box(0,135,360,1,'#966073')
 for(let j=0;j<90;j++)box(rand(360),137+rand(15),rand(10),1,rand(4)?'#513955':'#955161')
 // ground lights
 for(let j=0;j<22;j++)box(164+rand(123),133+rand(15),1+rand(9),1,rand(3)?brick:gold)
 // two-storey corner shop
 box(175,46,124,85,ink);box(178,49,117,78,brick)
 box(274,35,13,16,ink);box(277,37,8,11,'#645070');box(273,32,15,7,ink);box(275,34,11,2,lilac)
 for(let j=0;j<4;j++) {
    let v=(t+j*6)%24;box(278+Math.round(Math.sin(v/4)*3),29-v,4+(v>>2),3,'#b389a9')
 }
 box(169,43,134,9,ink);box(171,45,130,3,orange);box(173,45,125,1,cream)
 for(let i=0;i<46;i++)box(179+rand(110),53+rand(9),4,2,'#df6545')
 for(const x of [203,255])box(x,31,4,16,ink)
 box(197,21,69,26,ink);box(194,24,75,20,ink);box(197,24,69,19,orange)
 box(199,25,65,17,ink);text('APPS',209,27,2,cream)
 for(const x of [201,260])box(x,32,2,2,t%9?gold:cream)
 // inset windows, door, products
 box(179,75,116,48,ink)
 for(let x of [182,254]){
   box(x,81,38,33,gold);box(x,86,38,21,'#ffdf84')
   for(let j=0;j<5;j++){
     let h=3+rand(9);box(x+2+j*7,110-h,5,h,rand(2)?brick:orange)
     box(x+3+j*7,110-h,3,1,cream)
   }
   box(x,110,38,3,brick);box(x+18,79,2,36,ink)
   for(let i=0;i<3;i++)line(x+7+i*4,84,x+2+i*4,89,cream)
   box(x-1,116,40,2,orange)
 }
 box(223,81,28,47,orange);box(225,82,24,46,ink);box(227,84,20,27,gold)
 box(227,86,20,16,cream);box(227,114,20,11,brick);box(244,105,2,6,ink)
 box(256,89,31,13,ink);text('OPEN',260,92,1,t%33===0?brick:'#ff9363')
 // striped canvas
 for(let j=0;j<13;j++){
   let x=166+j*11
   box(x,64,11,14,ink);box(x+1,77,9,3,ink)
   let col=j%2?cream:orange
   box(x+1,65,10,9,col);box(x+1,74,10,2,j%2?'#ffc078':brick)
   box(x+2,76,8,2,j%2?'#ffc078':brick)
 }
 box(166,62,143,3,ink);box(168,65,139,1,'#ffefa9')
 for(const x of [174,296]){
    box(x,80,3,48,ink);box(x-3,87,9,13,ink);box(x-1,89,5,9,orange);box(x,89,3,8,cream)
 }
 box(220,127,33,3,ink);box(219,130,36,2,'#db8760')
 // potted plants
 for(const x of [186,289,314]){
    box(x-5,122,10,9,ink);box(x-3,124,6,5,brick)
    for(let j=0;j<12;j++){let dx=rand(10)-6,dy=rand(9);box(x+dx,112+dy,5,5,ink);box(x+dx+1,113+dy,3,2,'#57958b')}
 }
 // little delivery bot
 let y=107+Math.round(Math.sin(t/3))
 box(135,116,8,13,ink);box(137,118,5,8,brick)
 box(142,120,14,10,ink);box(144,121,10,6,orange)
 for(let x of [142,151])box(x,128,6,4,ink)
 box(139,y,20,14,ink);box(142,y-2,14,3,ink);box(141,y+1,16,11,orange)
 box(143,y,12,2,gold);box(145,y+3,13,7,ink)
 for(let x of [148,154])box(x,y+5,2,t%22?3:1,'#83fff2')
 box(145,y-6,1,5,ink);box(144,y-8,3,3,cream)
 box(154,119,12,11,ink);box(156,121,8,7,gold);box(159,121,2,4,brick)
 for(let i=0;i<4;i++)box(140+7*i,133,4,1,'#b76759')
}
let tick=0
draw(0)
if(!matchMedia('(prefers-reduced-motion: reduce)').matches)setInterval(()=>{if(!document.hidden)draw(++tick)},160)
