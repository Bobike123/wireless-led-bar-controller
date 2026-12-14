// Drives the phone page (../page.h) in headless Chrome against the box's real server and rules on localhost.
//   g++ firmware/ledbar/check/check.cpp -o /tmp/ledbar-check && node firmware/ledbar/check/page.mjs /tmp/ledbar-check [screenshot folder]
import { spawn } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import assert from 'node:assert/strict';

const [bin, shots = tmpdir()] = process.argv.slice(2);
const BOXFIX = readFileSync(new URL('../../../app/boxfix.js', import.meta.url), 'utf8');
const PORT = 18931, URL_ = `http://127.0.0.1:${PORT}/`;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const serve = () => spawn(bin, ['serve', String(PORT)], { stdio: 'inherit' });
let box = serve();
const state = async () => +(await (await fetch(URL_ + 's')).text()).split(' ')[1];
const reply = async () => (await (await fetch(URL_ + 's')).text()).split(' ');

const profile = mkdtempSync(tmpdir() + '/ledbar-chrome-');
const chrome = spawn('google-chrome-stable', ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`,
  '--no-first-run', '--disable-background-timer-throttling', 'about:blank'], { stdio: 'ignore' });
let ws;
try {
  let port;
  for (let i = 0; i < 100 && !port; i++) {
    await sleep(100);
    try { port = readFileSync(profile + '/DevToolsActivePort', 'utf8').split('\n'); } catch {}
  }
  ws = new WebSocket(`ws://127.0.0.1:${port[0]}${port[1]}`);
  await new Promise(r => ws.onopen = r);
  let id = 0;
  const waiting = new Map(), errors = [];
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.text);
    waiting.get(m.id)?.(m); waiting.delete(m.id);
  };
  const cdp = (method, params = {}, sessionId) => new Promise((ok, no) => {
    waiting.set(++id, m => m.error ? no(new Error(method + ': ' + m.error.message)) : ok(m.result));
    ws.send(JSON.stringify({ id, method, params, sessionId }));
  });

  async function phone(width = 390, height = 844, before = '') {
    const { targetId } = await cdp('Target.createTarget', { url: 'about:blank', newWindow: true });
    const { sessionId } = await cdp('Target.attachToTarget', { targetId, flatten: true });
    const p = (m, a) => cdp(m, a, sessionId);
    const js = async expression => (await p('Runtime.evaluate', { expression, returnByValue: true })).result.value;
    const size = (w, h) => p('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 2, mobile: true });
    await p('Runtime.enable'); await p('Page.enable'); await size(width, height);
    await p('Emulation.setTouchEmulationEnabled', { enabled: true });
    if (before) await p('Page.addScriptToEvaluateOnNewDocument', { source: before });
    await p('Page.navigate', { url: URL_ });
    await sleep(1200);
    await js(BOXFIX);   // as the app does
    const touch = (type, x, y) => p('Input.dispatchTouchEvent', { type, touchPoints: x === undefined ? [] : [{ x, y }] });
    // Press the knob of #k and move it by `part` of its travel (negative = leftwards), `dy` pixels down.
    async function drag(k, part, { dy = 0, end = 'touchEnd', during } = {}) {
      await p('Page.bringToFront');
      const g = await js(`(()=>{const e=document.getElementById('${k}'),i=e.firstElementChild,r=i.getBoundingClientRect();
        return{x:r.x+r.width/2,y:r.y+r.height/2,t:e.clientWidth-i.offsetWidth-12}})()`);
      await touch('touchStart', g.x, g.y);
      for (let s = 1; s <= 8; s++) {
        await touch('touchMove', g.x + g.t * part * s / 8, g.y + dy * s / 8);
        if (s === 1 && during) await during();   // held short of the quarter that switches
      }
      await touch(end);
      await sleep(350);
    }
    const attr = (k, a) => js(`document.getElementById('${k}').getAttribute('${a}')`);
    const x = k => js(`+document.getElementById('${k}').style.getPropertyValue('--x')`);
    const msg = () => js(`document.getElementById('msg').textContent`);
    const key = async (k, name) => {
      await p('Page.bringToFront');
      await js(`document.getElementById('${k}').focus()`);
      for (const type of ['keyDown', 'keyUp']) await p('Input.dispatchKeyEvent', { type, key: name });
      await sleep(350);
    };
    const shot = async name => writeFileSync(`${shots}/${name}.png`, Buffer.from((await p('Page.captureScreenshot')).data, 'base64'));
    const fits = () => js(`(()=>{const d=document.documentElement;return d.scrollWidth<=d.clientWidth&&d.scrollHeight<=d.clientHeight})()`);
    return { p, js, size, drag, attr, x, msg, key, shot, fits };
  }

  const a = await phone();
  assert.equal(await a.msg(), '');
  assert.equal(await a.attr('p', 'aria-disabled'), 'false');
  assert.equal(await a.attr('m', 'aria-disabled'), 'true', 'mode disabled while power off');
  await a.shot('portrait-off');

  // nothing but a long enough horizontal slide may switch
  await a.drag('p', 0); assert.equal(await state(), 0, 'tap');
  await a.drag('p', .15); assert.equal(await state(), 0, 'short slide'); assert.equal(await a.x('p'), 0, 'springs back');
  await a.drag('p', .2, { dy: 150 }); assert.equal(await state(), 0, 'vertical swipe');
  await a.drag('p', .15, { end: 'touchCancel' }); assert.equal(await state(), 0, 'cancelled');
  await a.drag('m', 1); assert.equal(await state(), 0, 'disabled mode');
  await a.js(`document.querySelector('#p i').dispatchEvent(new MouseEvent('click',{bubbles:true,detail:1}))`);
  await sleep(300); assert.equal(await state(), 0, 'click');

  await a.drag('p', .75); assert.equal(await state(), 1); assert.equal(await a.attr('p', 'aria-checked'), 'true');
  await sleep(600); await a.drag('m', 1); assert.equal(await state(), 2); assert.equal(await a.attr('m', 'aria-checked'), 'true');
  await a.shot('portrait-offroad');
  await a.drag('m', -.15); assert.equal(await state(), 2, 'short slide back');
  await a.drag('m', -.35); assert.equal(await state(), 1, 'a third of the way is enough');
  await sleep(600); await a.drag('m', 1); await a.drag('p', -1); assert.equal(await state(), 0, 'power off drops all');
  assert.equal(await a.x('m'), 0); assert.equal(await a.attr('m', 'aria-disabled'), 'true');
  // Mode straight after Power, no pause: app/boxfix.js holds the command until the box takes it
  await a.drag('p', 1); await a.drag('m', 1); await sleep(700);
  assert.equal(await state(), 2, 'quick second slide'); await a.drag('p', -1); assert.equal(await state(), 0);
  console.log('touch ok');

  await sleep(600); await a.key('p', 'ArrowRight'); assert.equal(await state(), 1);
  await sleep(600); await a.key('m', 'ArrowRight'); assert.equal(await state(), 2);
  await a.key('m', 'ArrowLeft'); assert.equal(await state(), 1);
  await a.key('p', 'ArrowLeft'); assert.equal(await state(), 0);
  await sleep(600); await a.js(`document.getElementById('p').click()`); await sleep(350);
  assert.equal(await state(), 1, 'screen reader activation');
  console.log('keyboard ok');

  const b = await phone(844, 390);
  assert.equal(await b.attr('p', 'aria-checked'), 'true');
  await a.drag('p', -1); await sleep(900);
  assert.equal(await b.attr('p', 'aria-checked'), 'false', 'second phone follows');
  await sleep(100); await b.drag('p', 1); await sleep(900);
  assert.equal(await a.attr('p', 'aria-checked'), 'true', 'first phone follows');
  // phone B holds the Mode knob while phone A turns the lights off and on again: B's command is stale
  await sleep(600);
  await b.drag('m', 1, { during: async () => {
    const [boot, , n] = await reply();
    await fetch(`${URL_}set?s=0`, { method: 'POST' });
    await sleep(600);
    await fetch(`${URL_}set?s=1&b=${boot}&n=${+n + 1}`, { method: 'POST' });
  } });
  assert.equal(await state(), 1, 'stale command rejected'); assert.equal(await b.x('m'), 0);
  // every open screen must show exactly what the box has
  const agree = async when => {
    await sleep(700);
    const s = await state();
    for (const ph of [a, b]) assert.deepEqual([await ph.attr('p', 'aria-checked'), await ph.attr('m', 'aria-checked')],
      [String(s > 0), String(s === 2)], 'mismatch ' + when);
  };
  await agree('after a stale command');
  await fetch(`${URL_}set?s=0`, { method: 'POST' });
  await agree('after a change from elsewhere');
  await sleep(600); await b.drag('p', 1); await agree('after the second screen switched on');
  await sleep(600); await b.drag('m', 1); await sleep(900);
  await b.shot('landscape-offroad');
  console.log('two phones ok');

  // box stops answering
  await a.drag('m', -1); assert.equal(await state(), 1);
  box.kill('SIGSTOP');
  await a.drag('p', -1);
  assert.equal(await a.attr('p', 'aria-checked'), 'false', 'shows the new state while unconfirmed');
  assert.equal(await a.x('p'), 0);
  await a.shot('portrait-pending');
  await sleep(2200);
  assert.equal(await a.x('p'), 1, 'gives up and shows the last known box state');
  await sleep(1500);
  assert.equal(await a.msg(), 'No connection');
  for (const k of ['p', 'm']) assert.equal(await a.attr(k, 'aria-disabled'), 'true');
  await a.drag('p', -1); assert.equal(await a.x('p'), 1, 'grey switches do not move');
  await a.shot('portrait-lost');
  // restart: new boot ID, everything off, and the open pages must not switch anything back on
  const exited = new Promise(r => box.on('exit', r));
  box.kill('SIGKILL'); await exited;
  box = serve(); await sleep(2500);
  assert.equal(await state(), 0, 'nothing re-sent after restart');
  assert.equal(await a.msg(), ''); assert.equal(await a.attr('p', 'aria-checked'), 'false');
  await a.drag('p', 1); assert.equal(await state(), 1, 'usable again');
  console.log('lost connection and restart ok');

  // the car's head unit: about 1280x590 is left after its bars and the app's
  await a.size(1280, 590); await sleep(300); assert.ok(await a.fits(), 'overflow on the head unit');
  for (const [w, h] of [[800, 1280], [1280, 800]]) {   // tablet: the two switches sit left and right
    await a.size(w, h); await sleep(300); assert.ok(await a.fits(), `overflow at ${w}x${h}`);
    assert.ok(await a.js(`(()=>{const[p,m]=['p','m'].map(k=>document.getElementById(k).getBoundingClientRect());return p.right<m.left&&Math.abs(p.y-m.y)<2})()`), `side by side at ${w}x${h}`);
    await a.shot('tablet-' + w);
  }
  for (const [w, h] of [[320, 568], [568, 320], [390, 844], [844, 390]]) {
    await a.size(w, h); await sleep(300); assert.ok(await a.fits(), `overflow at ${w}x${h}`);
    if (w === 568) await a.shot('small-landscape');
  }
  await a.p('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
  assert.equal(await a.js(`getComputedStyle(document.querySelector('#p i')).transitionProperty`), 'none');
  // the car's head unit: no AbortController, no clamp(). boxfix.js must make the switches usable
  const old = await phone(1280, 590, 'delete window.AbortController; CSS.supports = () => false');
  await sleep(900);                          // the first poll after the patch
  const height = () => old.js(`document.getElementById('p').offsetHeight`);
  assert.equal(await height(), 150, 'fallback styles'); assert.equal(await old.msg(), '');
  for (const h of [590, 720]) { await old.size(1280, h); await sleep(300); assert.ok(await old.fits(), `old overflow at ${h}`); }
  const was = await state();
  await sleep(600); await old.drag('p', was ? -1 : 1); assert.equal(await state(), was ? 0 : 1, 'old WebView switches');
  assert.deepEqual(errors.filter(e => !/AbortController/.test(e)), []);
  errors.length = 0;
  console.log('page: all checks pass');
} finally {
  ws?.close(); chrome.kill(); box.kill('SIGKILL');
  await sleep(500); rmSync(profile, { recursive: true, force: true });
}
