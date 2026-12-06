export async function run({p,h,wait,screen,move,point,cap,dir,ev}){
const item=k=>p.locator('.item-tray [data-item="'+k+'"]');
const shot=async id=>p.screenshot({path:dir+id+'.jpg',type:'jpeg',quality:92});
const action=(id,fn,dur=2.8)=>cap(id,{dur,n:12,trigger:'pointerdown'},fn);
for(const [s,k,stat] of [['home','pacifier','mood'],['home','rattle','mood'],['kitchen','milk_bottle','fullness']]){await screen(s);await h('grant',k,2);await h('setStat',stat,35);await action(k,()=>item(k).click(),k==='rattle'?1.2:2.8);await wait(600)}
await screen('changing');await h('setStat','hygiene',20);await h('grant','diaper_s',3);
await action('diaper',async()=>{await item('diaper_s').click();await shot('diaper-remove');const q=await move('hit_belly');await p.mouse.down();await p.mouse.move(q.x,q.y+82,{steps:6});await p.mouse.up();await shot('diaper-replace');let r=await item('diaper_s').boundingBox();await p.mouse.move(r.x+r.width/2,r.y+r.height/2);await p.mouse.down();await p.mouse.move(q.x,q.y,{steps:10});await p.mouse.up();await shot('diaper-end')});
await screen('tub');await h('setStat','hygiene',20);await h('grant','baby_soap',2);await item('baby_soap').click();
await cap('sponge',{dur:2,n:10},async()=>{for(const k of ['hit_head','hit_cheek_L','hit_chest','hit_hand_R','hit_belly','hit_arm_L','hit_foot_R','hit_hand_L']){const q=await move(k);await p.mouse.down();for(const dx of [-8,8,-8,8]){await p.mouse.move(q.x+dx,q.y,{steps:2});await wait(25)}await shot('sponge-contact');await p.mouse.up();if((await ev(()=>window.__babylove.hygiene.coverage))>=.5)break}});
console.log('scrubbed',await ev(()=>window.__babylove.hygiene));
let r=await p.locator('.bath-shower').boundingBox();if(r){await action('shower',async()=>{await p.mouse.move(r.x+r.width/2,r.y+r.height/2);await p.mouse.down();for(let i=0;i<12;i++){await p.mouse.move(190+70*Math.sin(i),r.y);await wait(220);if(i===5)await shot('shower-running')}await p.mouse.up()});}
await screen('light');for(const [id,on] of [['lamp-off',false],['lamp-on',true]]){await cap(id,{dur:1.5,n:10},async()=>{await wait(150);await h('setLamp',on)})}
}
