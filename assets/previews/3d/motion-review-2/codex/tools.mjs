export async function run({p,h,wait,screen,point,ev,write,dir}){
let rows=[],time=0;const mouse=p.mouse;
async function shot(dt=0){time+=dt;rows.push(await ev(([dt,offset])=>{window.step(dt);return {...qa(),offset,img:document.querySelector('#scene').toDataURL('image/jpeg',.96)}},[dt,time]))}
async function start(s){await screen(s);await ev(()=>freeze());await wait(900)}
const end=()=>ev(()=>thaw());const save=id=>{write(id,rows);rows=[];time=0};
const item=k=>p.locator('.item-tray [data-item="'+k+'"]');async function center(el){const r=await el.boundingBox();if(!r)throw Error('no button');return {x:r.x+r.width/2,y:r.y+r.height/2}}
const tap=async el=>{const q=await center(el);await mouse.click(q.x,q.y)};const full=id=>p.screenshot({path:dir+id+'.jpg',type:'jpeg',quality:95});
for(const [s,k,stat] of [['home','pacifier','mood'],['home','rattle','mood'],['kitchen','milk_bottle','fullness']]){await start(s);await h('grant',k,2);await h('setStat',stat,35);await shot();await tap(item(k));for(const dt of [50,100,100,100,50,40,60,100,120,500,800,650,250])await shot(dt);save(k);await end()}
await start('changing');await h('grant','diaper_s',3);await h('setStat','hygiene',20);
await shot();await tap(item('diaper_s'));await shot(60);await full('diaper-remove');let q=await point('hit_belly');await mouse.move(q.x,q.y);await mouse.down();await shot(100);await mouse.move(q.x,q.y+72);await shot(100);await mouse.up();await shot(40);await full('diaper-replace');await shot(200);let r=await center(item('diaper_s'));await mouse.move(r.x,r.y);await mouse.down();await mouse.move(r.x,r.y-50);await shot(120);await mouse.move(q.x,q.y);await shot(80);await mouse.up();await shot(50);await shot(400);await full('diaper-end');save('diaper');await end();
await start('tub');await h('grant','baby_soap',2);await h('setStat','hygiene',20);await tap(item('baby_soap'));
for(const k of ['hit_head','hit_cheek_L','hit_chest','hit_hand_L','hit_belly','hit_foot_L','hit_hand_R']){q=await point(k);await mouse.move(q.x,q.y);await mouse.down();await shot(80);await mouse.move(q.x+8,q.y+1);await shot(90);await mouse.move(q.x-8,q.y-1);await shot(90);await mouse.up();if(rows.at(-1).hyg.coverage>=.5)break}
await full('sponge-contact');save('sponge');await shot(500);
r=await center(p.locator('.bath-shower'));await mouse.move(r.x,r.y);await mouse.down();for(let i=0;i<20;i++){await mouse.move(r.x-70+Math.sin(i*.7)*52,r.y);await shot(160);if(i===3)await full('shower-running');if(!rows.at(-1).hyg.foam&&i>3)break}await mouse.up();await shot(100);save('shower');await end();
await start('light');for(const [id,on] of [['lamp-off',false],['lamp-on',true]]){await shot();await h('setLamp',on);for(const dt of [30,30,40,50,70,80,100,200,500])await shot(dt);save(id)}await end();
}
