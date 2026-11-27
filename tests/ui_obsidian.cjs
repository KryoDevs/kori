/* Prueba DOM de la conexión local al vault de Obsidian en Ajustes. */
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
w.HTMLDialogElement.prototype.close = function () { this.removeAttribute('open'); };
w.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
w.TextDecoder = TextDecoder;
w.TextEncoder = TextEncoder;

const requests = [];
let vault = { conectado: true, ruta: 'C:\\Users\\Kryo\\Documents\\Vault', mensaje: '' };
const modelos = {
  ok: true,
  actual: { modelo: 'qwen3:4b-instruct', contexto: 4096, hilos: 0, mantener: '30m' },
  perfiles: [],
  instalados: [{ nombre: 'qwen3:4b-instruct', parametros: '4B', gb: 2.5, bytes: 2_500_000_000,
    herramientas: true, piensa: false, contexto_max: 8192 }],
  catalogo: [], contextos: [4096, 8192], hilos_max: 4,
  mantener_opciones: { '30m': '30 minutos' },
  ram: { total_gb: 16, libre_gb: 12 }, uso: [], vram_gb: 0,
  carga: {}, nube: { modelos: [{ nombre: 'claude-haiku-5-5', nota: 'Claude Haiku' }],
    actual: 'claude-haiku-5-5', configurada: false },
  descarga: { activa: false, estado: '', modelo: '', completado: 0, total: 0 }, disco_libre_gb: 50,
};
const estado = {
  sin_internet: false, modo_tutor: false, cerebro: 'local', usuario: 'Kryo', datos: '/tmp/kori-data',
  permisos: 'desarrollo', elegir_modelo: false, preguntar_modelo: true, buscar_web: false,
  local: { ok: true, modelo: 'qwen3:4b-instruct', modelo_presente: true, modelos: ['qwen3:4b-instruct'] },
  nube: { configurada: false, modelo: 'claude-haiku-5-5', modelos: ['claude-haiku-5-5'] },
  claude_code: { instalado: false }, proyecto_activo: '', flujo: { activo: false, sesion: null, historial: [] },
  experto: { etiqueta: 'Combinado', modo: 'combinado', areas: [], catalogo: [] },
};
const respuesta = (data, status = 200) => ({ ok: status < 400, status, json: async () => data });
w.fetch = async (url, opts = {}) => {
  const body = opts.body ? JSON.parse(opts.body) : {};
  requests.push([url, body, opts.method || 'GET']);
  if (url === '/api/estado') return respuesta(estado);
  if (url === '/api/proyectos') return respuesta([]);
  if (url === '/api/tareas') return respuesta([]);
  if (url === '/api/historial') return respuesta([]);
  if (url === '/api/modelos') return respuesta(modelos);
  if (url === '/api/perfil') return respuesta({ texto: '' });
  if (url === '/api/skills') return respuesta([]);
  if (url === '/api/obsidian' && opts.method !== 'POST') return respuesta(vault);
  if (url === '/api/obsidian' && opts.method === 'POST') {
    if (body.ruta === 'ruta-invalida') return respuesta({ error: 'La carpeta del vault no existe.' }, 400);
    vault = body.ruta
      ? { conectado: true, ruta: body.ruta, mensaje: '' }
      : { conectado: false, ruta: '', mensaje: '' };
    return respuesta({ ok: true, ...vault });
  }
  if (url === '/api/config') return respuesta({ ok: true });
  return respuesta({ ok: true });
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = () => new Promise((resolve) => setTimeout(resolve, 25));

(async () => {
  await tick(); await tick();
  $('btnAjustes').click();
  await tick(); await tick();
  assert($('dlgAjustes').hasAttribute('open'));
  assert.equal($('ajObsidianRuta').value, 'C:\\Users\\Kryo\\Documents\\Vault');
  assert($('ajObsidianEstado').textContent.includes('Conectado'));

  $('ajObsidianRuta').value = 'D:\\Notas\\Mi vault';
  $('btnGuardarObsidian').click();
  await tick(); await tick();
  assert(requests.some(([url, body, method]) => url === '/api/obsidian' && method === 'POST'
    && body.ruta === 'D:\\Notas\\Mi vault'));
  assert($('ajObsidianEstado').textContent.includes('Conectado'));

  $('ajObsidianRuta').value = 'ruta-invalida';
  $('btnGuardarObsidian').click();
  await tick(); await tick();
  assert($('ajObsidianEstado').textContent.includes('no existe'));

  $('btnDesconectarObsidian').click();
  await tick(); await tick();
  assert(requests.some(([url, body, method]) => url === '/api/obsidian' && method === 'POST' && body.ruta === ''));
  assert($('ajObsidianEstado').textContent.includes('Sin conectar'));

  console.log('OK: Ajustes conecta, guarda, muestra errores y desconecta el vault local de Obsidian.');
  w.close();
})().catch((e) => { console.error(e); w.close(); process.exitCode = 1; });
