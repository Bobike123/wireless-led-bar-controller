// The app runs this on the box's page (firmware/ledbar/page.h) once it has loaded (Main.reveal), so the car's head unit
// (Android 8.1, old WebView) works without reflashing the box. firmware/ledbar/check/page.mjs tests the page with it.
// XHR instead of the page's fetch + AbortController (Chrome 66); its timeout really cancels. `take` is the page's.
// The box refuses a switch-up within 500 ms of the last change (firmware/ledbar/logic.h UP_WAIT_MS), which made a quick second
// slide jump back: such a command is held until the box will take it. Down and Off always go at once.
var seen = '', since = 0;   // "<boot> <state>" of the last reply, and when it became that
window.ask = function (url, method) {
  return new Promise(function (ok, no) {
    var want = /set\?s=([12])&/.exec(url);
    var wait = want && +want[1] > +seen.charAt(9) ? Math.max(0, since + 550 - Date.now()) : 0;
    setTimeout(function () {
      var x = new XMLHttpRequest();
      x.open(method, url);
      x.timeout = Math.max(1, 1900 - wait);   // over before the page gives up (2 s): no late switching
      x.onload = function () {
        var now = x.responseText.slice(0, 10);
        if (now !== seen) { seen = now; since = Date.now(); }
        take(x.responseText);
        ok();
      };
      x.onerror = x.ontimeout = no;
      x.send();
    }, wait);
  });
};
// clamp() and max() need Chrome 79: without them the switches have no height.
if (!(window.CSS && CSS.supports('height', 'clamp(1px,2px,3px)'))) {
  var s = document.createElement('style');
  s.textContent = 'body{font:700 24px/1.2 system-ui,sans-serif;padding:12px 16px 8px}main{grid-gap:32px}'
    + 'h1{margin-bottom:10px}.ends{margin-top:10px}.sw{height:150px}:focus{outline:0}@media(max-height:480px){.sw{height:90px}}';
  document.head.appendChild(s);
}
