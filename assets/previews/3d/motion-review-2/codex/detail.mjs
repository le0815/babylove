export async function run({p,h,ev,screen,wait,write,point,dir}){
await ev(async()=>{const url=performance.getEntriesByType('resource').map(x=>x.name).find(x=>x.includes('/three.js?'));const T=await import(url);const orig=T.Scene.prototype.onBeforeRender;T.Scene.prototype.onBeforeRender=function(r,s,c,...rest){window.pass={r,s:this,c};return orig.call(this,r,s,c,...rest)};
window.detail=(sign,room)=>{const {r,s,c}=pass;const V=()=>new T.Vector3(),pos=n=>s.getObjectByName(n).getWorldPosition(V()),target=pos('hit_belly').lerp(pos('hit_chest'),.45);const cam=c.clone();cam.position.copy(target).add(new T.Vector3(sign*.93,.39,.25).normalize().multiplyScalar(.65));cam.near=.33;cam.fov=52;cam.aspect=390/693;cam.updateProjectionMatrix();cam.lookAt(target);cam.updateMatrixWorld();r.render(s,cam);const img=r.domElement.toDataURL('image/jpeg',.96);
let gaps={};if(room==='dark'){const bed=s.getObjectByName('room_static');const ray=new T.Raycaster();let model;s.traverse(o=>{if(o.isSkinnedMesh)model=o});const g=model.geometry;for(const side of ['L','R']){let min=Infinity,count=0;const sk=g.attributes.skinIndex,weights=g.attributes.skinWeight;const hand=pos('hit_hand_'+side);ray.set(hand.clone().add(new T.Vector3(0,.035,0)),new T.Vector3(0,-1,0));let hit=ray.intersectObject(bed,true)[0];if(!hit)continue;
for(let i=0;i<sk.count;i++){let j=0;for(let a=1;a<4;a++)if(weights.getComponent(i,a)>weights.getComponent(i,j))j=a;
if(!new RegExp('^'+side+'_(Hand|Thumb|Index|Mid|Ring|Pinky)').test(model.skeleton.bones[sk.getComponent(i,j)].name))continue;const v=model.localToWorld(model.getVertexPosition(i,V()));min=Math.min(min,v.y-hit.point.y);count++}gaps[side]={min,count,bed:hit.point.y}}}
r.render(s,c);return {img,gaps}}});
for(const [room,base,list] of [['kitchen','highchair',[1,3]],['tub','tub',[1]],['dark','sleep',[0,1,2]]]){await screen(room);await ev(()=>freeze());await wait(900);
for(const i of list){const name=base+'_idle'+['','_b','_c','_d'][i];await h('playIdle',name);let prev=0,rows=[];const times=room==='dark'?[0,900,1600,2400,3200,4000,4900]:room==='kitchen'&&i===3?[0,700,1400,2100,3100,3800,4600,5900]:[0,900,1125,1800,2100,2800,3750,4300];
for(const t of times){await ev(dt=>step(dt),t-prev);prev=t;rows.push(await ev(([t,room])=>({...qa(),offset:t,...detail(room==='dark'?-1:1,room)}),[t,room]))}write('detail-'+name,rows)}
await ev(()=>thaw())}
}
