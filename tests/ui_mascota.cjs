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

  const nativa = new JSDOM('<button id="btnMascotaFlotante"></button><p id="notaPie"></p>', {
    url: 'http://localhost/', runScripts: 'outside-only',
  });
  const nw = nativa.window, nb = nw.document.getElementById('btnMascotaFlotante');
  const estados = [];
  let visible = true;
  nw.pywebview = { api: {
    mascota_estado: async () => ({ disponible: true, visible }),
    mascota_alternar: async () => ({ disponible: true, visible: visible = !visible }),
    mascota_actualizar_estado: async (valor) => { estados.push(valor); },
  } };
  nw.eval(fs.readFileSync('static/mascota.js', 'utf8'));
  nw.dispatchEvent(new nw.Event('pywebviewready'));
  await tick();
  assert.equal(nb.getAttribute('aria-pressed'), 'true');
  nw.dispatchEvent(new nw.CustomEvent('kori:estado-mascota', { detail: 'pensando' }));
  nw.dispatchEvent(new nw.CustomEvent('kori:estado-mascota', { detail: 'pensando' }));
  assert.deepEqual(estados, ['pensando']);
  nw.dispatchEvent(new nw.Event('kori:dormir'));
  assert.deepEqual(estados, ['pensando', 'descanso']);
  nb.click(); await tick();
  assert.equal(nb.getAttribute('aria-pressed'), 'false');
  nb.click(); await tick();
  assert.equal(nb.getAttribute('aria-pressed'), 'true');
  nw.dispatchEvent(new nw.CustomEvent('kori:mascota-nativa', { detail: { disponible: true, visible: false } }));
  assert.equal(nb.getAttribute('aria-pressed'), 'false');
  nw.close();

  const pet = new JSDOM(fs.readFileSync('static/mascota-escritorio.html', 'utf8'), {
    url: 'http://localhost/mascota-escritorio.html', runScripts: 'outside-only',
  });
  let chat = 0, ocultar = 0;
  pet.window.pywebview = { api: { mascota_abrir_chat: () => { chat++; }, mascota_ocultar: () => { ocultar++; } } };
  pet.window.eval(fs.readFileSync('static/mascota-escritorio.js', 'utf8'));
  const pd = pet.window.document;
  pd.getElementById('mascotaDescanso').click();
  assert.equal(pd.getElementById('mascotaEstado').textContent, 'Descansando');
  assert(pd.getElementById('mascotaImagen').src.endsWith('kori-dormido.webp'));
  pet.window.koriActualizarEstado('pensando');
  assert.equal(pd.getElementById('mascotaEstado').textContent, 'Pensando…');
  assert.equal(pd.querySelector('.mascota').dataset.estado, 'pensando');
  pet.window.koriActualizarEstado('descanso');
  assert.equal(pd.getElementById('mascotaEstado').textContent, 'Descansando');
  pd.getElementById('mascotaChat').click();
  pd.getElementById('mascotaOcultar').click();
  assert.equal(chat, 1); assert.equal(ocultar, 1);
  pet.window.close();
  console.log('Mascota: OK');
})().catch(error => { console.error(error); process.exitCode = 1; });
