// The switch page: served by the box over Wi-Fi, and cut into the app by app/build.sh.
// The phone page, served by http.h: two slide switches, Power and Mode. The state reply is "<boot> <state> <n>"
// (state 0 off, 1 normal, 2 off-road; see logic.h). check/page.mjs drives this page in a headless browser.
// Several screens may be open at once (phone, tablet): each polls and shows only what the box says.
// The app patches this page for old WebViews (app/boxfix.js): check that file when changing ask() or the styles.
// Colours follow the bar and the app (app/res): white = Power / Normal, amber = Off-road. Comic-ink outlines, hard shadows and the
// softer white match the Bluetooth app around it (app/src/ledbar/bt/Look.java).
#pragma once
static const char PAGE[] PROGMEM = R"HTML(<!doctype html>
<html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name=color-scheme content=dark>
<link rel=icon href=data:,>
<title>Light bar</title>
<style>
*{box-sizing:border-box;margin:0;-webkit-tap-highlight-color:transparent;-webkit-user-select:none;user-select:none}
body{background:#000;color:#cbced6;font:700 clamp(20px,6vmin,32px)/1.2 system-ui,sans-serif;height:100vh;height:100dvh;
 display:flex;flex-direction:column;
 padding:max(12px,env(safe-area-inset-top)) max(16px,env(safe-area-inset-right)) max(8px,env(safe-area-inset-bottom)) max(16px,env(safe-area-inset-left))}
main{flex:1;min-height:0;display:grid;grid-template-columns:minmax(0,1fr);grid-auto-rows:1fr;gap:16px}
@media(orientation:landscape),(min-width:600px){main{grid-template-columns:repeat(2,minmax(0,1fr));gap:28px}}
section{display:flex;flex-direction:column;justify-content:center;gap:10px}
h1{font-size:1em;font-weight:900;text-align:center;text-shadow:3px 3px 0 #272b35}
.sw{position:relative;height:clamp(76px,26vmin,140px);border:3px solid #cbced6;border-radius:6px;background:#14161c;
 box-shadow:inset 0 -7px 0 #0c0d11,4px 4px 0 #5c4300;touch-action:none;cursor:pointer;transition:background .2s ease}
.sw i{position:absolute;top:5px;bottom:5px;width:44%;left:calc(6px + var(--x,0)*(56% - 12px));border:3px solid #000;border-radius:4px;
 background:#cbced6;box-shadow:inset 0 -7px 0 #9aa1ad,inset 0 2px 0 #eef0f4,3px 3px 0 #000;
 color:#000;display:flex;align-items:center;justify-content:center;font-style:normal;font-size:1.5em;
 touch-action:none;cursor:grab;transition:left .18s cubic-bezier(.23,1,.32,1),transform .12s cubic-bezier(.23,1,.32,1)}
.sw i::after{content:"\203A\203A\203A"}
.sw[aria-checked=true] i::after{content:"\2039\2039\2039"}
.sw.drag i{transition:none;cursor:grabbing;transform:translate(2px,2px);box-shadow:inset 0 -7px 0 #9aa1ad,1px 1px 0 #000}
#p[aria-checked=true]{background:#cbced6;box-shadow:inset 0 -7px 0 #9aa1ad,4px 4px 0 #5c6070}
#m[aria-checked=true]{background:#ffb000;border-color:#ffb000;box-shadow:inset 0 -7px 0 #b87f00,4px 4px 0 #5c4300}
.sw[aria-checked=true] i{background:#14161c;box-shadow:inset 0 -7px 0 #000,3px 3px 0 #000;color:#cbced6}
#m[aria-checked=true] i{color:#ffb000}
.sw:focus-visible{outline:4px solid #ffb000;outline-offset:4px}
.sw[aria-disabled=true]{filter:grayscale(1);opacity:.4;cursor:default}
.ends{display:flex;justify-content:space-between;padding:0 6%;white-space:nowrap;color:#9aa1ad}
.sw[aria-checked=false]+.ends span:first-child,.sw[aria-checked=true]+.ends span:last-child{color:#cbced6}
p{min-height:1.4em;text-align:center;color:#ff8a80}
/* tablet: side by side (above), and bigger */
@media(min-width:600px) and (min-height:600px){body{font-size:34px}main{gap:40px}.sw{height:clamp(150px,24vmin,220px)}}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
</style>
<main>
<section><h1 aria-hidden=true>Power</h1>
<div id=p class=sw role=switch tabindex=0 aria-label="Power" aria-checked=false aria-disabled=true><i></i></div>
<div class=ends aria-hidden=true><span>Off</span><span>On</span></div></section>
<section><h1 aria-hidden=true>Mode</h1>
<div id=m class=sw role=switch tabindex=0 aria-label="Mode: Off-road" aria-checked=false aria-disabled=true><i></i></div>
<div class=ends aria-hidden=true><span>Normal</span><span>Off-road</span></div></section>
</main>
<p id=msg role=status></p>
<script>
const sw={p:document.getElementById('p'),m:document.getElementById('m')};
let box={b:'',s:0,n:0}, heard=-1e9;            // last reply from the box, and when
const pend={}, drag={};                        // commands not yet confirmed; fingers on a knob
const now=()=>performance.now();
const isOn=k=>k=='p'?box.s>0:box.s==2;         // what the box commands, never a guess
// What the switches show (optimistic): the wanted state at once; back to the box's if it is not confirmed.
const shows=k=>k=='m'&&!shows('p')?false:pend[k]?pend[k].on:isOn(k);
const online=()=>now()-heard<3000;
const usable=k=>online()&&(k=='p'||box.s>0);

function draw(){
  for(const k in sw){
    const e=sw[k];
    if(drag[k]&&!usable(k))delete drag[k];
    e.setAttribute('aria-checked',shows(k));
    e.setAttribute('aria-disabled',!online()||k=='m'&&!shows('p'));
    e.classList.toggle('drag',!!drag[k]);
    if(!drag[k])e.style.setProperty('--x',shows(k)?1:0);
  }
  const text=online()?'':'No connection';
  const msg=document.getElementById('msg');
  if(msg.textContent!=text)msg.textContent=text;
}

function take(reply){
  const r=/^([0-9a-f]{8}) ([012]) (\d+)$/.exec(reply);
  if(!r)return;
  heard=now();
  const got={b:r[1],s:+r[2],n:+r[3]};
  if(got.b==box.b&&got.n<box.n)return;         // an older reply that arrived late
  if(got.b!=box.b)for(const k in pend)delete pend[k];
  box=got;
  for(const k in pend)if(isOn(k)==pend[k].on)delete pend[k];
}

async function ask(url,method){
  const stop=new AbortController(), t=setTimeout(()=>stop.abort(),2000);
  try{take(await(await fetch(url,{method,cache:'no-store',signal:stop.signal})).text())}
  finally{clearTimeout(t)}
}

// One command, sent once, carrying the wanted state and what the user was looking at. Never re-sent.
function set(k,on,seen){
  if(!usable(k)||on==(pend[k]?pend[k].on:isOn(k)))return draw();
  const s=k=='p'?(on?1:0):(on?2:1);
  if(!s)delete pend.m;
  const mine=pend[k]={on,t:now()};
  draw();
  ask('/set?s='+s+'&b='+seen.b+'&n='+seen.n,'POST')
    .then(()=>{if(pend[k]==mine)delete pend[k];draw()},()=>{});   // no answer: the 2 s timer gives up
}

// Slide only: starts on the knob, follows the finger, and switches as soon as it is a quarter of the way. A tap does nothing.
for(const k in sw){
  const e=sw[k], knob=e.firstElementChild;
  const move=ev=>{
    const d=drag[k];
    if(!d||ev.pointerId!=d.id)return;
    const dx=ev.clientX-d.px, dy=ev.clientY-d.py;
    if(!d.locked){
      if(Math.hypot(dx,dy)<8)return;
      if(Math.abs(dy)>Math.abs(dx)){delete drag[k];return draw()}    // a vertical swipe is not ours
      d.locked=true;
    }
    d.x=Math.max(0,Math.min(1,d.from+dx/(e.clientWidth-knob.offsetWidth-12)));
    e.style.setProperty('--x',d.x);
    // far enough: switch at once (the knob snaps to the end), no need to get there or let go
    if(Math.abs(d.x-d.from)>=.25){delete drag[k];set(k,d.from<.5,d.seen)}
  };
  knob.onpointerdown=ev=>{
    if(!ev.isPrimary||ev.button||drag[k]||!usable(k))return;
    ev.preventDefault();
    e.focus({preventScroll:true,focusVisible:false});
    knob.setPointerCapture(ev.pointerId);
    const from=+e.style.getPropertyValue('--x');
    drag[k]={id:ev.pointerId,px:ev.clientX,py:ev.clientY,from,x:from,seen:box};
    draw();
  };
  knob.onpointermove=move;
  knob.onpointerup=ev=>{
    move(ev);
    if(drag[k]&&drag[k].id==ev.pointerId){delete drag[k];draw()}   // let go short of a quarter: nothing
  };
  knob.onpointercancel=knob.onlostpointercapture=ev=>{if(drag[k]&&drag[k].id==ev.pointerId){delete drag[k];draw()}};
  e.onkeydown=ev=>{
    const on={ArrowRight:true,ArrowUp:true,ArrowLeft:false,ArrowDown:false,' ':!isOn(k),Enter:!isOn(k)}[ev.key];
    if(on===undefined)return;
    ev.preventDefault();
    if(!ev.repeat)set(k,on,box);
  };
  e.onclick=ev=>{if(ev.detail==0)set(k,!isOn(k),box)};   // screen reader activation; a finger tap has detail 1
}

async function watch(){
  try{await ask('/s','GET')}catch(e){}
  draw();
  setTimeout(watch,400);                        // how fast other screens' changes show up
}
setInterval(()=>{
  for(const k in pend)if(now()-pend[k].t>2000||!online())delete pend[k];
  draw();
},200);
watch();
</script>
)HTML";
static_assert(sizeof(PAGE) < 8192, "page over 8 KB");
