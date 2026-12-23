/* Flujo sin ratón real: servidor y resultados simulados. */
const { JSDOM } = require('jsdom');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const dom = new JSDOM(fs.readFileSync(path.join(root, 'static/index.html'), 'utf8'), { url: 'http://localhost/', runScripts: 'outside-only' });
const w = dom.window, $ = id => w.document.getElementById(id);
w.HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', ''); };
w.HTMLDialogElement.prototype.close = function () { this.removeAttribute('open'); this.dispatchEvent(new w.Event('close')); };
w.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
w.TextDecoder = TextDecoder; w.TextEncoder = TextEncoder;
const id = 'a'.repeat(32), respuesta = data => ({ ok: true, status: 200, json: async () => data });
let preparar = [], ejecutar = [], cancelar = [], resolverEjecucion, resolverPreparar, demoraPreparar = false;
w.fetch = async (url, opts = {}) => {
  const cuerpo = JSON.parse(opts.body || '{}');
  if (url === '/api/puntero/preparar') {
    preparar.push(cuerpo);
    const plan = { id: `plan-${preparar.length}`, x: cuerpo.x, y: cuerpo.y, limites: [-100, -50, 300, 200], espera_segundos: 5, vigencia_segundos: 30 };
    if (demoraPreparar) return new Promise(resolve => { resolverPreparar = () => resolve(respuesta(plan)); });
    return respuesta(plan);
  }
  if (url === '/api/puntero/ejecutar') {
    ejecutar.push(cuerpo);
    return new Promise(resolve => { resolverEjecucion = () => resolve(respuesta({ estado: 'cancelado' })); });
  }
  if (url === '/api/puntero/cancelar') { cancelar.push(cuerpo); return respuesta({ cancelado: true }); }
  if (url === '/api/estado') return respuesta({ cerebro: 'local', sin_internet: true, preguntar_modelo: false, local: { ok: true, modelo: 'qwen', modelo_presente: true }, nube: {}, claude_code: {}, experto: { modo: 'combinado', areas: [], catalogo: [] } });
  if (url === '/api/proyectos' || url === '/api/tareas' || url.startsWith('/api/historial')) return respuesta([]);
  if (url.startsWith('/api/conversaciones')) return respuesta({ activa: id, ids: [id], conversaciones: [], retencion: 30 });
  return respuesta({ ok: true });
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = () => new Promise(resolve => setTimeout(resolve, 30));
(async () => {
  await tick(); await tick();
  assert.equal(preparar.length, 0); assert.equal(ejecutar.length, 0);
  $('btnPuntero').click(); $('punteroX').value = '-20'; $('punteroY').value = '30';
  $('btnPrepararPuntero').click(); await tick();
  assert.deepEqual(preparar[0], { x: -20, y: 30 });
  assert.equal(ejecutar.length, 0, 'preparar no ejecuta');
  assert.match($('punteroEstado').textContent, /-20, 30/);
  assert.equal($('punteroX').disabled, true);
  $('btnAprobarPuntero').click(); await tick();
  assert.deepEqual(ejecutar[0], { id: 'plan-1', confirmar: true });
  $('btnDetenerPuntero').click(); await tick();
  assert.deepEqual(cancelar[0], { id: 'plan-1' });
  assert.match($('punteroEstado').textContent, /detenida/);
  resolverEjecucion(); await tick();
  assert.match($('punteroEstado').textContent, /detenida/, 'respuesta antigua no sobrescribe la parada');
  demoraPreparar = true; $('btnPrepararPuntero').click(); await tick();
  $('btnCerrarPuntero').click(); resolverPreparar(); await tick();
  assert.deepEqual(cancelar[1], { id: 'plan-2' }, 'preparación tardía se invalida');
  assert.equal(ejecutar.length, 1);
  console.log('OK: vista previa manual, aprobación, parada y respuesta tardía del puntero.'); w.close();
})().catch(error => { console.error(error); w.close(); process.exitCode = 1; });
