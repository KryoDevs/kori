const { JSDOM } = require('jsdom');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const dom = new JSDOM('<button id="btnMascotaFlotante"></button><p id="notaPie"></p>', {
  url: 'http://localhost/', runScripts: 'outside-only',
});
const w = dom.window;
const btn = w.document.getElementById('btnMascotaFlotante');
const tick = () => new Promise((resolve) => setTimeout(resolve, 0));
let resolveWindow, requests = 0;
const pip = new JSDOM('<!doctype html><html><head></head><body></body></html>', { url: 'http://localhost/' }).window;
pip.close = () => { pip.closed = true; pip.dispatchEvent(new pip.Event('pagehide')); };
w.documentPictureInPicture = { requestWindow: () => { requests++; return new Promise(resolve => { resolveWindow = resolve; }); } };
w.eval(fs.readFileSync('static/mascota.js', 'utf8'));
(async () => {
  btn.click();
  assert.equal(btn.disabled, true);
  btn.click();
  assert.equal(requests, 1);
  resolveWindow(pip);
  await tick();
  assert.equal(btn.disabled, false);
  assert.equal(btn.getAttribute('aria-pressed'), 'true');
  w.dispatchEvent(new w.CustomEvent('kori:estado-mascota', { detail: 'pensando' }));
  assert.equal(pip.document.getElementById('koriPipEstado').textContent, 'Pensando…');
  assert.equal(pip.document.querySelector('.kori-pip__frame').dataset.estado, 'pensando');
  btn.click();
  assert.equal(btn.getAttribute('aria-pressed'), 'false');
  assert.equal(w.document.getElementById('notaPie').textContent, 'Cerraste la mascota flotante.');
  dom.window.close();
  console.log('Mascota: OK');
})().catch(error => { console.error(error); process.exitCode = 1; });
