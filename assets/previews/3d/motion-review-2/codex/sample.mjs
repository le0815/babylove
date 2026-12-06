import fs from "node:fs";
export async function run({p,h,wait,screen,point,ev,write,dir}){
for(const room of (process.env.ROOMS||'home,changing').split(',')){
await screen(room);await h('playIdle',room==='home'?'stand_idle':'lie_idle');
await ev(()=>freeze());await wait(850);
const step=ms=>ev(ms=>window.step(ms),ms);
for(const [name,k] of Object.entries({head:'hit_head',cheek:'hit_cheek_L',chest:'hit_chest',belly:'hit_belly',foot:'hit_foot_L',hand:'hit_hand_L',stroke:'hit_head',hold:'hit_cheek_L',look:'hit_head',spam:'hit_belly'})){
if(fs.existsSync(dir+'frames/sample-'+room+'-'+name+'/log.json'))continue;
await step(3500);let q=await point(k);const mouse=p.mouse;await mouse.move(q.x,q.y);
let rows=[];const snap=async off=>{rows.push(await ev(offset=>({...qa(),offset,img:document.querySelector('#scene').toDataURL('image/jpeg',.96)}),off))};
await snap(-1);await mouse.down();if(!['look','stroke','hold'].includes(name))await mouse.up();let prev=0;
for(const t of [0,33,67,100,150,250,400,600,850,1100,1500,...(name==='hold'?[1950,2000,2100,2350]:[])]){
if(name==='spam'&&t>0&&t<=600){await mouse.down();await mouse.up()}
if(name==='look'&&[0,400,850].includes(t))await mouse.move(q.x+(t===400?80:-80),q.y-38);
if(name==='stroke'&&t>=67&&t<=600)await mouse.move(q.x+([67,150,400].includes(t)?20:-20),q.y);
await step(t-prev);prev=t;if((name==='stroke'||name==='look')&&t===1100||name==='hold'&&t===2100)await mouse.up();
await snap(t);
}
write('sample-'+room+'-'+name,rows);
}
await ev(()=>thaw());
}
}
