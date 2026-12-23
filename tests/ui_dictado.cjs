/* Micrófono y motor simulados; no se accede al dispositivo ni a Whisper. */
const { JSDOM } = require('jsdom');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const dom = new JSDOM(fs.readFileSync(path.join(root, 'static/index.html'), 'utf8'), { url: 'http://localhost/', runScripts: 'outside-only', pretendToBeVisual: true });
const w = dom.window, $ = id => w.document.getElementById(id);
w.HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', ''); };
w.HTMLDialogElement.prototype.close = function () { this.removeAttribute('open'); this.dispatchEvent(new w.Event('close')); };
w.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
w.TextDecoder = TextDecoder; w.TextEncoder = TextEncoder;
let paradas = 0, capturas = 0, peticiones = [], chat = 0, procesador, resolverPermiso, permisoPendiente = false, resolverTexto, demora = false;
Object.defineProperty(w.navigator, 'mediaDevices', { value: { getUserMedia: async () => {
  capturas++;
  const stream = { getTracks: () => [{ stop: () => paradas++ }] };
  if (permisoPendiente) return new Promise(resolve => { resolverPermiso = () => resolve(stream); });
  return stream;
} } });
const nodo = () => ({ connect() {}, disconnect() {} });
w.AudioContext = class {
  constructor() { this.sampleRate = 48000; this.destination = {}; }
  async resume() {} async close() {}
  createMediaStreamSource() { return nodo(); }
  createScriptProcessor() { procesador = nodo(); return procesador; }
  createGain() { return { ...nodo(), gain: { value: 0 } }; }
};
const id = 'a'.repeat(32), respuesta = data => ({ ok: true, status: 200, json: async () => data });
w.fetch = async (url, opts = {}) => {
  if (url === '/api/voz-local/estado') return respuesta({ motor: true, modelo: true, ruta_modelo: 'prueba' });
  if (url === '/api/voz-local/transcribir') {
    peticiones.push(JSON.parse(opts.body));
    if (demora) return new Promise(resolve => { resolverTexto = () => resolve(respuesta({ texto: 'resultado viejo' })); });
    return respuesta({ texto: 'Hola desde voz', truncado: false });
  }
  if (url === '/api/chat') { chat++; return respuesta({}); }
  if (url === '/api/estado') return respuesta({ cerebro: 'local', sin_internet: true, preguntar_modelo: false, local: { ok: true, modelo: 'qwen', modelo_presente: true }, nube: {}, claude_code: {}, experto: { modo: 'combinado', areas: [], catalogo: [] } });
  if (url === '/api/proyectos' || url === '/api/tareas' || url.startsWith('/api/historial')) return respuesta([]);
  if (url.startsWith('/api/conversaciones')) return respuesta({ activa: id, ids: [id], conversaciones: [], retencion: 30 });
  return respuesta({ ok: true });
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = () => new Promise(resolve => setTimeout(resolve, 30));
function producirAudio() { procesador.onaudioprocess({ inputBuffer: { getChannelData: () => new Float32Array(9600).fill(0.25) } }); }
(async () => {
  await tick(); await tick();
  assert.equal(capturas, 0);
  $('btnDictadoLocal').click(); await tick();
  assert.match($('dictadoRequisitos').textContent, /encontrado/);
  $('btnGrabarLocal').click(); await tick(); producirAudio();
  assert.equal(peticiones.length, 0);
  $('btnDetenerDictado').click(); await tick();
  assert.equal(paradas, 1); assert.equal(peticiones.length, 1); assert.equal(peticiones[0].confirmar, true);
  const wav = Buffer.from(peticiones[0].datos, 'base64');
  assert.equal(wav.toString('ascii', 0, 4), 'RIFF'); assert.equal(wav.readUInt32LE(24), 16000); assert.equal(wav.readUInt32LE(40), 6400);
  assert.equal($('dictadoTexto').value, 'Hola desde voz');
  $('entrada').value = 'Previo'; $('btnUsarDictado').click();
  assert.match($('entrada').value, /Previo Hola desde voz/); assert.equal(chat, 0);
  assert(w.sessionStorage.getItem(`kori-borrador-v1:${id}`).includes('Hola desde voz'));
  $('btnDictadoLocal').click(); $('btnGrabarLocal').click(); await tick(); producirAudio();
  demora = true; $('btnDetenerDictado').click(); await tick(); $('btnCerrarDictado').click(); $('btnDictadoLocal').click(); resolverTexto(); await tick();
  assert.equal($('dictadoTexto').value, '', 'se descarta el resultado obsoleto');
  $('btnGrabarLocal').click(); await tick();
  Object.defineProperty(w.document, 'hidden', { configurable: true, value: true });
  w.document.dispatchEvent(new w.Event('visibilitychange')); await tick();
  assert.equal(paradas, 3, 'la pista se detiene cuando se oculta la ventana');
  Object.defineProperty(w.document, 'hidden', { configurable: true, value: false });
  permisoPendiente = true; $('btnGrabarLocal').click(); await tick(); $('btnCerrarDictado').click(); resolverPermiso(); await tick();
  assert.equal(paradas, 4, 'la pista con permiso tardío se detiene');
  console.log('OK: dictado simulado, WAV, revisión, borrador y cancelaciones.'); w.close();
})().catch(error => { console.error(error); w.close(); process.exitCode = 1; });
