import {chromium} from 'playwright';
import fs from 'node:fs';
import {fileURLToPath} from 'node:url';
const dir=fileURLToPath(new URL('.',import.meta.url)), fixture=JSON.parse(fs.readFileSync('tests/fixtures/save-v4.json'));
const b=await chromium.launch({channel:'chrome',args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage','--disk-cache-dir='+dir+'.cache']});
const p=await b.newPage({viewport:{width:390,height:844},deviceScaleFactor:1});p.setDefaultTimeout(30000);
p.on('pageerror',e=>console.log('PAGE',String(e)));
await p.addInitScript(f=>{Date.now=()=>f.savedAt+60000+performance.now();const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(type,opts){return original.call(this,type,type.startsWith('webgl')?{...opts,preserveDrawingBuffer:true}:opts)};localStorage.setItem('babylove.save',JSON.stringify(f)); window.qa=()=>{const h=window.__babylove;return {t:performance.now(),clip:h.idleClip,phase:h.clipTime,frame:h.frameCount,reaction:h.reaction,path:h.reactionPath,target:h.lastGesture?.target,gesture:h.lastGesture?.gesture.type,hyg:h.hygiene,pet:h.petting,points:Object.fromEntries(['head_top','hit_head','hit_belly','hit_hand_L','hit_hand_R','hit_foot_L','hit_foot_R','mouth'].map(k=>[k,h.screenPointOf(k)]))}};},fixture);
const wait=t=>p.waitForTimeout(t), ev=(fn,arg)=>p.evaluate(fn,arg);
if(['sample','tools','blend','detail','verify'].includes(process.argv[2]))await p.addInitScript(()=>{
 const native=performance.now.bind(performance), raf=requestAnimationFrame.bind(window);let cb,offset=0,t=null;
 performance.now=()=>t??native()+offset;
 requestAnimationFrame=f=>f.name==='frame'?raf(ts=>{if(t===null)f(ts+offset);else cb=f}):raf(f);
 window.freeze=()=>{t=performance.now()};
 window.thaw=()=>{offset=t-native();t=null;if(cb){const f=cb;cb=null;requestAnimationFrame(f)}};
 window.step=dt=>{if(!cb)throw Error('no frame');t+=dt;let f=cb;cb=null;const prev=requestAnimationFrame;window.requestAnimationFrame=g=>{if(g.name==='frame'){cb=g;return 0}return prev(g)};try{f(t)}finally{window.requestAnimationFrame=prev}};
 for(const n of ['pointerdown','pointermove','pointerup'])window.addEventListener(n,e=>{if(t!==null)Object.defineProperty(e,'timeStamp',{value:t})},true)
});
await p.routeWebSocket('**' , socket=>{});
await p.goto('http://127.0.0.1:4181'+(process.argv[2]==='side'?'/?review=1':''));await p.waitForFunction(()=>window.__babylove?.ready);
const h=(m,...args)=>ev(([m,args])=>window.__babylove[m](...args),[m,args]);
function write(id,rows){fs.mkdirSync(dir+'frames/'+id,{recursive:true});rows.forEach((r,i)=>{if(r.img){fs.writeFileSync(dir+'frames/'+id+'/'+i+'.jpg',Buffer.from(r.img.split(',')[1],'base64'));delete r.img}});fs.writeFileSync(dir+'frames/'+id+'/log.json',JSON.stringify(rows));console.log(id,rows.length,rows.at(-1)?.target,rows.at(-1)?.gesture)}
async function cap(id,opts,action){await ev(opts=>{const {n=10,dur,phase=false,trigger}=opts;window.rows=[];window.done=false;let start=performance.now(),idx=0,last=-1;let fired=!trigger;
if(trigger){let r=qa();r.img=document.querySelector('#scene').toDataURL('image/jpeg',.94);r.offset=-1;rows.push(r)};if(trigger)window.addEventListener(trigger,e=>{start=e.timeStamp;fired=true},{capture:true,once:true});
const shot=(now)=>{if(window.done)return;const h=window.__babylove,v=phase?h.clipTime:(now-start)/1000;const goal=phase?(idx===n-1?dur+.025:(idx/(n-2))*(dur-.35)):(opts.ts?.[idx]??idx*dur/(n-1));if(fired&&(phase&&idx===n-1?v<last:v>=goal-.0001)){const c=document.querySelector('#scene'),r=qa();r.offset=now-start;r.img=c.toDataURL('image/jpeg',.94);rows.push(r);idx++;if(idx===n){window.done=true;return}}if(fired)last=v;requestAnimationFrame(shot)};requestAnimationFrame(shot)},opts);
console.log('capture',id);if(action)await action();await p.waitForFunction(()=>window.done,null,{timeout:90000});write(id,await ev(()=>rows));}
async function screen(s){await h('playIdle',null);if(['changing','tub'].includes(s))await h('bathMode',s);else await h('go',['dark','light'].includes(s)?'sleep':s);if(['light','dark'].includes(s))await h('setLamp',s==='light');await wait(450)}
try{
if(process.argv[2]==='side'){await ev(()=>window.__babylove.review.setCamera('side'));for(const key of ['idle','wave_arms','grasp']){await ev(k=>window.__babylove.review.step(k),key);await cap('side-'+key,{dur:key==='grasp'?.25:1.7,n:8})}}
else{
await p.getByRole('button',{name:'Tiếp tục',exact:true}).evaluate(el=>el.click());await wait(700);const gift=p.getByRole('button',{name:'Nhận quà'});await gift.waitFor();await gift.evaluate(el=>el.click());console.log("gift closed");
const point=k=>ev(k=>window.__babylove.screenPointOf(k),k);const move=async(k,dx=0,dy=0)=>{let q=await point(k);await p.mouse.move(q.x+dx,q.y+dy);return q};const click=async k=>{await move(k);await p.mouse.down();await p.mouse.up()};
if(process.argv[2]==='idle'){
for(const [room,base,durs] of [['home','stand',[6,6,7,6]],['kitchen','highchair',[5,5,6,7]],['tub','tub',[4,5,6]],['changing','lie',[5,6,7,6]],['light','lie',[5,6,7,6]],['dark','sleep',[5,8,8]]]){await screen(room);for(let i=0;i<durs.length;i++){let clip=base+'_idle'+['','_b','_c','_d'][i];await h('playIdle',clip);await cap(room+'-'+clip,{dur:durs[i],phase:true})}}}
else if(process.argv[2]==='touch'){
for(const s of ['home','changing']){await screen(s);for(const [name,key] of Object.entries({head:'hit_head',cheek:'hit_cheek_L',chest:'hit_chest',belly:'hit_belly',hand:'hit_hand_L',foot:'hit_foot_L',stroke:'hit_head',hold:'hit_cheek_R',spam:'hit_belly',look:'hit_head'})){await wait(1400);await move(key);const ts=[0,.033,.067,.1,.2,.4,.7,1,1.25,1.5];await cap(s+'-'+name,{n:10,dur:1.5,ts:name==='hold'?[0,.1,.4,.8,1.3,1.8,2,2.15,2.4,2.65]:ts,trigger:name==='look'?null:'pointerdown'},async()=>{if(name==='look'){let q=await point(key);await p.mouse.down();for(const dx of [-78,78,-78]){await p.mouse.move(q.x+dx,q.y);await wait(460)}await p.mouse.up()}
else if(name==='stroke'){const q=await move(key);await p.mouse.down();for(let i=0;i<8;i++){await p.mouse.move(q.x+(i%2? -20:20),q.y,{steps:3});await wait(65)}await p.mouse.up()}
else if(name==='hold'){await p.mouse.down();await wait(2050);await p.mouse.up()}
else if(name==='spam'){for(let i=0;i<8;i++){await click(key);await wait(45)}}else await click(key)})}}}
else {await import(process.argv[2]==='sample'?'./sample.mjs':process.argv[2]==='tools'?'./tools.mjs':process.argv[2]==='verify'?'./verify.mjs':process.argv[2]==='detail'?'./detail.mjs':process.argv[2]==='blend'?'./blend.mjs':'./care.mjs').then(m=>m.run({p,h,wait,screen,move,point,cap,dir,write,ev}))}
}
}finally{await b.close()}
