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
  deviceScaleFactor: 3,
  mobile: false,
});
await send('Page.navigate', { url });
await sleep(3500);
const ev = await send('Runtime.evaluate', {
  returnByValue: true,
  expression: `JSON.stringify({inner:[innerWidth,innerHeight], stage:document.querySelector('#stage').getBoundingClientRect().toJSON(), canvas:[document.querySelector('#scene').width,document.querySelector('#scene').height], frames: window.__babylove?.frameCount, ticks: window.__babylove?.coreTickCount, calls: window.__babylove?.rendererInfo.render.calls, dbg: document.querySelector('.render-debug')?.textContent})`,
});
console.log(ev.result.result.value);
const shot = await send('Page.captureScreenshot', { format: 'png' });
fs.writeFileSync(out, Buffer.from(shot.result.data, 'base64'));
ch.kill();
process.exit(0);
