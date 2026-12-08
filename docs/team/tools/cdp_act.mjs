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
await sleep(3500);

const q = async () =>
  (
    await send('Runtime.evaluate', {
      returnByValue: true,
      expression:
        'JSON.stringify((({gesture,target})=>gesture&&({type:gesture.type,target}))(window.__babylove.lastGesture||{}))',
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
const res = {};
await m('mousePressed', 180, 320);
await sleep(80);
await m('mouseReleased', 180, 320);
await sleep(100);
res.tapCenter = await q();
await m('mousePressed', 30, 600);
await sleep(80);
await m('mouseReleased', 30, 600);
await sleep(100);
res.tapFloor = await q();
await m('mousePressed', 180, 320);
await sleep(2300);
res.holdBeforeUp = await q();
await m('mouseReleased', 180, 320);
await sleep(100);
await m('mousePressed', 100, 320);
for (let i = 1; i <= 20; i++) {
  await m('mouseMoved', 100 + i * 8, 320);
  await sleep(20);
}
await m('mouseReleased', 260, 320);
await sleep(100);
res.stroke = await q();
await m('mousePressed', 60, 300);
await m('mouseMoved', 150, 300);
await m('mouseMoved', 250, 300);
await m('mouseReleased', 250, 300);
await sleep(100);
res.swipe = await q();
for (let i = 0; i < 7; i++) {
  await m('mousePressed', 180, 320);
  await sleep(30);
  await m('mouseReleased', 180, 320);
  await sleep(60);
}
await sleep(100);
res.spam7 = await q();
console.log(JSON.stringify(res));
const shot = await send('Page.captureScreenshot', { format: 'png' });
fs.writeFileSync(out, Buffer.from(shot.result.data, 'base64'));
ch.kill();
process.exit(0);
