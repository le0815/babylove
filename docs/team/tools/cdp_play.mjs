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

const P = async (n) =>
  JSON.parse(
    await ev(
      'JSON.stringify(window.__babylove.screenPointOf(' +
        JSON.stringify(n) +
        '))',
    ),
  );
const dir = out;
fs.mkdirSync(dir, { recursive: true });
const rec = async (name, n, gap, action) => {
  const t0 = Date.now();
  let k = 0;
  const job = (async () => {
    for (let i = 0; i < n; i++) {
      await shotTo(
        dir + '/' + name + '_' + String(i).padStart(2, '0') + '.png',
      );
      await sleep(gap);
    }
  })();
  if (action) await action();
  await job;
  res[name] = await ev(
    'JSON.stringify({r:window.__babylove.reaction,pet:window.__babylove.petting,cam:window.__babylove.camera})',
  );
};
await sleep(1500);
await rec('a_idle', 8, 600);
let p = await P('hit_head');
await rec('b_head', 8, 120, async () => {
  await tap(p.x, p.y);
});
await sleep(1500);
p = await P('hit_cheek_R');
await rec('c_cheek', 8, 120, async () => {
  await tap(p.x, p.y);
});
await sleep(1500);
p = await P('hit_head');
await rec('d_stroke', 8, 250, async () => {
  await m('mousePressed', p.x - 90, p.y);
  for (let i = 1; i <= 60; i++) {
    await m('mouseMoved', p.x - 90 + i * 3, p.y + Math.sin(i / 6) * 8);
    await sleep(30);
  }
  await m('mouseReleased', p.x + 90, p.y);
});
await sleep(1500);
await rec('e_look', 8, 250, async () => {
  await m('mousePressed', 40, 250);
  for (let i = 0; i <= 40; i++) {
    await m('mouseMoved', 40 + i * 7, 250 + Math.sin(i / 5) * 150);
    await sleep(40);
  }
  await m('mouseReleased', 320, 250);
});
await sleep(1500);
p = await P('hit_belly');
await rec('f_spam', 8, 250, async () => {
  for (let i = 0; i < 14; i++) {
    await tap(p.x, p.y);
    await sleep(120);
  }
});
await rec('g_hold', 8, 300, async () => {
  await m('mousePressed', p.x, p.y);
  await sleep(2400);
  await m('mouseReleased', p.x, p.y);
});
await sleep(2000);
p = await P('hit_lamp');
await rec('h_sleep', 8, 300, async () => {
  await tap(p.x, p.y);
});
const pb = await P('hit_head');
await rec('i_stir', 6, 200, async () => {
  await tap(pb.x, pb.y);
});
console.log(JSON.stringify(res));
const shot = await send('Page.captureScreenshot', { format: 'png' });
fs.writeFileSync(out, Buffer.from(shot.result.data, 'base64'));
ch.kill();
process.exit(0);
