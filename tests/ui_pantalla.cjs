/* Flujo simulado: ninguna captura ni OCR reales. */
const { JSDOM } = require('jsdom');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const dom = new JSDOM(fs.readFileSync(path.join(root, 'static/index.html'), 'utf8'), {
  url: 'http://localhost/', runScripts: 'outside-only',
});
const w = dom.window, $ = (id) => w.document.getElementById(id);
w.HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', ''); };
w.HTMLDialogElement.prototype.close = function () { this.removeAttribute('open'); this.dispatchEvent(new w.Event('close')); };
w.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
w.TextDecoder = TextDecoder; w.TextEncoder = TextEncoder;
w.HTMLMediaElement.prototype.play = async () => {};
w.HTMLMediaElement.prototype.pause = () => {};
Object.defineProperty(w.HTMLVideoElement.prototype, 'videoWidth', { get: () => 800 });
Object.defineProperty(w.HTMLVideoElement.prototype, 'videoHeight', { get: () => 600 });
w.HTMLCanvasElement.prototype.getContext = () => ({ drawImage() {} });
w.HTMLCanvasElement.prototype.toDataURL = () => 'data:image/png;base64,c2ludGV0aWNh';
let capturas = 0, paradas = 0, mensajesEnviados = 0, ocrs = [];
let resolverOcr, demorar = false, resolverCaptura, esperarCaptura = false;
Object.defineProperty(w.navigator, 'mediaDevices', { value: { getDisplayMedia: async (opts) => {
  capturas++; assert.equal(opts.audio, false);
  const stream = { getTracks: () => [{ stop: () => { paradas++; } }] };
  if (esperarCaptura) return new Promise((resolve) => { resolverCaptura = () => resolve(stream); });
  return stream;
} } });
const id = 'a'.repeat(32);
const respuesta = (data) => ({ ok: true, status: 200, json: async () => data });
w.fetch = async (url, opts = {}) => {
  const cuerpo = JSON.parse(opts.body || '{}');
  if (url === '/api/pantalla/ocr') {
    ocrs.push(cuerpo);
    if (demorar) return new Promise((resolve) => { resolverOcr = () => resolve(respuesta({ texto: 'respuesta vieja' })); });
    return respuesta({ texto: 'Texto de prueba', truncado: false });
  }
  if (url === '/api/chat') { mensajesEnviados++; return respuesta({}); }
  if (url === '/api/estado') return respuesta({ cerebro: 'local', sin_internet: true, preguntar_modelo: false,
    local: { ok: true, modelo: 'qwen', modelo_presente: true }, nube: {}, claude_code: {},
    experto: { modo: 'combinado', areas: [], catalogo: [] } });
  if (url === '/api/proyectos' || url === '/api/tareas' || url.startsWith('/api/historial')) return respuesta([]);
  if (url.startsWith('/api/conversaciones')) return respuesta({ activa: id, ids: [id], conversaciones: [], retencion: 30 });
  return respuesta({ ok: true });
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = () => new Promise((resolve) => setTimeout(resolve, 30));
(async () => {
  await tick(); await tick();
  assert.equal(capturas, 0); assert.equal(ocrs.length, 0);
  $('btnPantalla').click();
  assert($('dlgPantalla').open);
  $('btnCapturarPantalla').click(); await tick();
  assert.equal(capturas, 1); assert.equal(paradas, 1);
  assert.equal($('pantallaVista').hidden, false);
  assert.equal(ocrs.length, 0, 'la vista previa no inicia OCR');
  $('btnOcrPantalla').click(); await tick();
  assert.equal(ocrs.length, 1); assert.equal(ocrs[0].confirmar, true);
  assert.equal($('pantallaTexto').value, 'Texto de prueba');
  $('entrada').value = 'Mi borrador';
  $('btnUsarPantalla').click();
  assert($('entrada').value.includes('Mi borrador'));
  assert($('entrada').value.includes('Texto de prueba'));
  assert.equal(mensajesEnviados, 0, 'añadir al borrador no envía el chat');
  assert.equal($('pantallaVista').hidden, true);
  assert.equal($('pantallaTexto').value, '');
  assert(w.sessionStorage.getItem(`kori-borrador-v1:${id}`).includes('Texto de prueba'));

  $('btnPantalla').click(); $('btnCapturarPantalla').click(); await tick();
  demorar = true; $('btnOcrPantalla').click(); await tick();
  $('btnCerrarPantalla').click(); $('btnPantalla').click();
  resolverOcr(); await tick();
  assert.equal($('pantallaTexto').value, '', 'ignora OCR tras cerrar o abrir de nuevo');

  esperarCaptura = true; $('btnCapturarPantalla').click(); await tick();
  $('btnCerrarPantalla').click(); resolverCaptura(); await tick();
  assert(paradas >= 3, 'la pista tardía debe detenerse al cerrar');
  assert.equal($('pantallaVista').hidden, true);
  console.log('OK: captura optativa, OCR local simulado, borrador y cancelación.');
  w.close();
})().catch((e) => { console.error(e); w.close(); process.exitCode = 1; });
