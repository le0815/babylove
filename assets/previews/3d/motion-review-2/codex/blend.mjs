import fs from 'node:fs';
export async function run({p,h,wait,screen,ev,write,dir}){
await ev(async()=>{const url=performance.getEntriesByType('resource').map(x=>x.name).find(x=>x.includes('/three.js?'));const T=await import(url);const orig=T.Scene.prototype.onBeforeRender;T.Scene.prototype.onBeforeRender=function(r,s,c,...rest){window.pass={r,s:this,c};return orig.call(this,r,s,c,...rest)};
window.angle=()=>{const {r,s,c}=window.pass;const vector=n=>s.getObjectByName(n).getWorldPosition(new T.Vector3());const target=vector('hit_belly').lerp(vector('hit_head'),.45);const cam=c.clone(), v=c.getWorldPosition(new T.Vector3()).sub(target),dist=v.length();cam.position.copy(target).add(new T.Vector3(.83,.46,.33).normalize().multiplyScalar(dist*.93));cam.lookAt(target);cam.updateMatrixWorld();r.render(s,cam);const img=r.domElement.toDataURL('image/jpeg',.96);r.render(s,c);return img}});
for(const [room,base,durs] of [['home','stand',[6,6,7,6]],['kitchen','highchair',[5,5,6,7]],['tub','tub',[4,5,6]],['changing','lie',[5,6,7,6]],['light','lie',[5,6,7,6]],['dark','sleep',[5,8,8]]]){
await screen(room);await ev(()=>freeze());await wait(850);
const step=ms=>ev(ms=>window.step(ms),ms), snap=(offset,angle=false)=>ev(([offset,side])=>({...qa(),offset,img:side?window.angle():document.querySelector('#scene').toDataURL('image/jpeg',.96)}),[offset,angle]);
for(let i=0;i<durs.length;i++){const name=base+'_idle'+['','_b','_c','_d'][i],id=room+'-'+name;if(fs.existsSync(dir+'frames/'+id+'/log.json')&&id!=='home-stand_idle')continue;
await h('playIdle',name);let rows=[];let prev=0;
for(const f of [0,.125,.25,.375,.5,.625,.75,.875,.989,1.009]){const t=durs[i]*1000*f;await step(t-prev);prev=t;rows.push(await snap(t))}write(id,rows)}
let sides=[];for(const i of [0,1,2]){await h('playIdle',base+'_idle'+['','_b','_c'][i]);await step(2000);sides.push(await snap(2000,true));await step(1100);sides.push(await snap(3100,true))}write('oblique-'+room,sides);
await h('playIdle',base+'_idle');await h('playIdle',null);let found=false;
for(let loop=0;loop<5&&!found;loop++){const ph=await ev(()=>window.__babylove.clipTime);await step(Math.max(0,(durs[0]-ph)*1000-65));let rows=[await snap(-65)];for(const dt of [34,35,34,34,34,34,34,34,34,34,34,34]){await step(dt);rows.push(await snap(rows.at(-1).offset+dt))}if(rows.at(-1).clip!==rows[0].clip){write('blend-'+room,rows);found=true}}
await ev(()=>thaw());
}
}
