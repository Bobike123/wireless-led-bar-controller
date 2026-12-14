// Self-check of bt.js with a fake box: node app/check.mjs
import assert from 'node:assert';
import { readFileSync } from 'node:fs';

const sent = [], taken = [];
globalThis.window = globalThis;
globalThis.take = r => taken.push(r);
globalThis.Ble = { ask: (id, command) => { sent.push(command); setTimeout(() => window.bt(id, command === '0  0' ? null : '0000abcd 1 7'), 1); } };
(0, eval)(readFileSync(new URL('bt.js', import.meta.url), 'utf8'));

await window.ask('/s', 'GET');
await window.ask('/set?s=2&b=0000abcd&n=7', 'POST');
await assert.rejects(window.ask('/set?s=0&b=&n=0', 'POST'));   // no answer from the box = failure, not success
assert.deepStrictEqual(sent, ['', '2 0000abcd 7', '0  0']);
assert.deepStrictEqual(taken, ['0000abcd 1 7', '0000abcd 1 7']);
console.log('bt.js ok');
