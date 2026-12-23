/* Descarga y Ollama simulados; no se realizan peticiones de red reales. */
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
const respuesta = data => ({ ok: true, status: 200, json: async () => data });
const id = 'a'.repeat(32);
let estado = 'descargando', activa = true, cancelar = 0, falloCancelar = false;
const modelos = () => ({ ok: true, instalados: [], catalogo: [], perfiles: [], contextos: [8192], mantener_opciones: { '30m': '30 minutos' },
  actual: { modelo: 'qwen', contexto: 8192, hilos: 0, mantener: '30m' },
  uso: [], carga: {}, descarga: { modelo: 'modelo-simulado', activa, estado, completado: 2, total: 10, error: '' },
  ram: null, hilos_max: 4, disco_libre_gb: 30, nube: { modelos: [], actual: '', configurada: false }, compatible: {} });
w.fetch = async url => {
  if (url === '/api/modelos') return respuesta(modelos());
  if (url === '/api/modelos/cancelar') {
    cancelar++;
    if (falloCancelar) throw new Error('conexión perdida');
    estado = 'cancelando'; return respuesta({ ok: true, solicitada: true });
  }
  if (url === '/api/estado') return respuesta({ cerebro: 'local', sin_internet: false, preguntar_modelo: false,
    local: { ok: true, modelo: 'qwen', modelo_presente: true }, nube: {}, claude_code: {}, experto: { modo: 'combinado', areas: [], catalogo: [] } });
  if (url === '/api/proyectos' || url === '/api/tareas' || url.startsWith('/api/historial')) return respuesta([]);
  if (url.startsWith('/api/conversaciones')) return respuesta({ activa: id, ids: [id], conversaciones: [], retencion: 30 });
  return respuesta({ ok: true });
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = () => new Promise(resolve => setTimeout(resolve, 40));
(async () => {
  await tick(); await tick(); $('btnAjustes').click(); await tick(); await tick();
  assert.match($('ajDescargaTxt').textContent, /Descargando modelo-simulado/);
  falloCancelar = true; $('btnCancelarDescarga').click(); await tick();
  assert.match($('ajDescargaTxt').textContent, /No se pudo confirmar/);
  assert.equal($('btnCancelarDescarga').disabled, false);
  falloCancelar = false; $('btnCancelarDescarga').click(); await tick(); await tick();
  assert.equal(cancelar, 2);
  assert.match($('ajDescargaTxt').textContent, /Parada solicitada/);
  assert.match($('ajDescargaTxt').textContent, /podría continuar/);
  assert.equal($('btnCancelarDescarga').disabled, true);
  estado = 'cancelada'; activa = false;
  $('btnCerrarAjustes').click(); $('btnAjustes').click(); await tick(); await tick();
  assert.match($('ajDescargaTxt').textContent, /podría continuar/);
  assert.equal($('btnCancelarDescarga').hidden, true);
  console.log('OK: cancelación de descarga simulada, error y límites visibles.'); w.close();
})().catch(error => { console.error(error); w.close(); process.exitCode = 1; });
