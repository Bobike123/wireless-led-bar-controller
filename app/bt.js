// Added to the box's page (firmware/ledbar/page.h) by build.sh, after app/boxfix.js (old WebView styles): the page's
// ask(url, method) goes over Bluetooth through Main.Bridge instead of HTTP. `take` is the page's own function.
// As in boxfix.js, a switch-up within 500 ms of the last change is held back, or the box would refuse it.
var waiting = {}, serial = 0, seen = '', since = 0;
window.bt = function (id, reply) {   // Main.answer
  var w = waiting[id];
  if (!w) return;
  delete waiting[id];
  clearTimeout(w.t);
  if (!reply) return w.no();
  if (reply.slice(0, 10) !== seen) { seen = reply.slice(0, 10); since = Date.now(); }
  take(reply);
  w.ok();
};
window.ask = function (url) {
  return new Promise(function (ok, no) {
    var m = /set\?s=(\d)&b=([0-9a-f]*)&n=(\d+)/.exec(url);
    var command = m ? m[1] + ' ' + m[2] + ' ' + m[3] : '';
    var wait = m && +m[1] > +seen.charAt(9) ? Math.max(0, since + 550 - Date.now()) : 0;
    setTimeout(function () {
      var id = ++serial;
      waiting[id] = { ok: ok, no: no, t: setTimeout(function () { delete waiting[id]; no(); }, Math.max(1, 1900 - wait)) };
      Ble.ask(id, command);
    }, wait);
  });
};
