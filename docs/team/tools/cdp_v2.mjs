const [, , url, w, h, out] = process.argv;
const { spawn } = await import('node:child_process');
const fs = await import('node:fs');
const port = 9333 + Math.floor(Math.random() * 500);
const ch = spawn(
  'google-chrome',
  [
    '--headless=new',
    '--no-sandbox',
    '--use-angle=swiftshader',
    '--enable-unsafe-swiftshader',
    '--hide-scrollbars',
    '--remote-debugging-port=' + port,
    '--user-data-dir=/tmp/claude-1000/cdp-' + port,
    '--window-size=' + w + ',' + h,
    'about:blank',
  ],
  { stdio: 'ignore' },
);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let targets;
for (let i = 0; i < 50; i++) {
  try {
    targets = await (await fetch('http://127.0.0.1:' + port + '/json')).json();
    if (targets.find((t) => t.type === 'page')) break;
  } catch {}
  await sleep(200);
}
const page = targets.find((t) => t.type === 'page');
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
let id = 0;
const pend = new Map();
ws.onmessage = (e) => {
  const m = JSON.parse(e.data);
  if (m.id && pend.has(m.id)) {
    pend.get(m.id)(m);
    pend.delete(m.id);
  }
};
const send = (method, params = {}) =>
  new Promise((r) => {
    const i = ++id;
    pend.set(i, r);
    ws.send(JSON.stringify({ id: i, method, params }));
  });
await send('Emulation.setDeviceMetricsOverride', {
  width: +w,
  height: +h,
  deviceScaleFactor: 1,
  mobile: false,
});
await send('Page.navigate', { url });
await sleep(500);

const ev = async (e) =>
  (
    await send('Runtime.evaluate', {
      returnByValue: true,
      awaitPromise: true,
      expression: e,
    })
  ).result.result.value;
const m = (type, x, y) =>
  send('Input.dispatchMouseEvent', {
    type,
    x,
    y,
    button: 'left',
    buttons: type === 'mouseReleased' ? 0 : 1,
    clickCount: 1,
  });
const tap = async (x, y) => {
  await m('mousePressed', x, y);
  await sleep(60);
  await m('mouseReleased', x, y);
};
const shotTo = async (p) => {
  const s = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(p, Buffer.from(s.result.data, 'base64'));
};
const res = {};
for (let i = 0; i < 40 && !(await ev('!!window.__babylove?.ready')); i++)
  await sleep(250);
res.ready = await ev('!!window.__babylove?.ready');
res.err = await ev('document.querySelector("#ui")?.innerText');
await sleep(1500);

const st = async () =>
  JSON.parse(
    await ev(
      'JSON.stringify({r:window.__babylove.reaction,p:window.__babylove.reactionPath,t:window.__babylove.lastGesture?.target,g:window.__babylove.lastGesture?.gesture?.type,asleep:window.__babylove.asleep,cam:window.__babylove.camera,lamp:window.__babylove.lampOn})',
    ),
  );
const P = async (n) =>
  JSON.parse(
    await ev(
      'JSON.stringify(window.__babylove.screenPointOf(' +
        JSON.stringify(n) +
        '))',
    ),
  );
await sleep(1500);
res.dbg = await ev('document.querySelector(".render-debug")?.textContent');
await shotTo(out.replace('.png', '_day.png'));
for (const n of [
  'hit_head',
  'hit_cheek_L',
  'hit_belly',
  'hit_hand_R',
  'hit_foot_L',
]) {
  const p = await P(n);
  res['pt_' + n] = p;
  await tap(p.x, p.y);
  await sleep(300);
  res[n] = await st();
  if (n === 'hit_head') await shotTo(out.replace('.png', '_laugh.png'));
  await sleep(1800);
}
let p = await P('hit_head');
await m('mousePressed', p.x - 60, p.y);
for (let i = 1; i <= 60; i++) {
  await m('mouseMoved', p.x - 60 + i * 2, p.y);
  await sleep(30);
}
res.stroke = await st();
await shotTo(out.replace('.png', '_pet.png'));
await m('mouseReleased', p.x + 60, p.y);
await sleep(1500);
p = await P('hit_head');
for (let i = 0; i < 8; i++) {
  await tap(p.x, p.y);
  await sleep(60);
}
await sleep(200);
for (let i = 0; i < 3; i++) {
  await tap(p.x, p.y);
  await sleep(200);
}
await sleep(500);
res.spam = await st();
await shotTo(out.replace('.png', '_cry.png'));
await sleep(2500);
p = await P('hit_lamp');
await tap(p.x, p.y);
await sleep(1800);
res.lampOff = await st();
await shotTo(out.replace('.png', '_sleep.png'));
res.dbgSleep = await ev('document.querySelector(".render-debug")?.textContent');
console.log(JSON.stringify(res, null, 1));
const shot = await send('Page.captureScreenshot', { format: 'png' });
fs.writeFileSync(out, Buffer.from(shot.result.data, 'base64'));
ch.kill();
process.exit(0);
