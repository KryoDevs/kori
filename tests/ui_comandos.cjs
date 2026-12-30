/* Prueba DOM de los comandos locales del chat (/ayuda /estado /prueba …)
   y de la sección Rutinas de Kori en Ajustes. Stub real de /api/comando
   y /api/rutinas; triggers de UI siempre por clicks/teclas. */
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
w.confirm = () => true;

const comandosRespuestas = {
  '/ayuda': { comando: 'ayuda', error: false, respuesta: 'Comandos locales de Kori:\n\n/ayuda — esta lista.' },
  '/prueba': { comando: 'prueba', error: false, respuesta: 'Cadena íntegra: 7 evento(s) enlazados con SHA-256.' },
  '/rutinas': { comando: 'rutinas', error: false, respuesta: '1. 11:00 · Pausa: Estira · todos los días' },
};
const estadoServidor = () => ({
  sin_internet: false, cerebro: 'local', usuario: 'Kryo', datos: '/tmp/kori-data', permisos: 'desarrollo',
  local: { ok: true, modelo: 'qwen3:4b-instruct', modelo_presente: true, modelos: ['qwen3:4b-instruct'] },
  nube: { configurada: false, modelo: '', modelos: [] }, claude_code: { instalado: false },
  proyecto_activo: '', flujo: { activo: false, sesion: null, historial: [] },
  cowork: { activo: false, sesion_activa: '' }, experto: { etiqueta: 'Local', modo: 'local', areas: [], catalogo: [] },
});
const response = (data) => ({ ok: true, json: async () => data });
const llamadasChat = [];
const conversacionId = 'a'.repeat(32);
let rutinas = [];
let errorRutinas = [];
w.fetch = async (url, opts = {}) => {
  const body = JSON.parse(opts.body || '{}');
  if (url === '/api/estado') return response(estadoServidor());
  if (url === '/api/comando') {
    const r = comandosRespuestas[body.texto];
    return r ? response(r) : response({ comando: '', error: true, respuesta: 'No conozco ese comando.' });
  }
  if (url === '/api/rutinas') {
    if (opts.method === 'POST') {
      if (body.accion === 'agregar') {
        rutinas.push({ id: rutinas.length + 1, nombre: body.nombre, hora: body.hora, texto: body.texto, dias: [] });
        return response({ rutinas, errores: errorRutinas });
      }
      if (body.accion === 'quitar') {
        rutinas = rutinas.filter((r) => r.id !== body.id);
        return response({ rutinas, errores: [] });
      }
    }
    return response({ rutinas });
  }
  if (url === '/api/chat') { llamadasChat.push(body); return response({ ok: false, status: 409, json: async () => ({ error: 'no hay turno aquí' }) }); }
  if (url === '/api/autocuidado') return response({ reparaciones: [], avisos: [], sano: true });
  if (url === '/api/capacidades') return response({ perfil: 'desarrollo', sandbox: {} });
  if (url === '/api/mcp') return response({ servidores: [], avisos: [], herramientas: 0 });
  if (url === '/api/tareas') return response([]);
  if (url === '/api/proyectos') return response([]);
  if (url.startsWith('/api/conversaciones') && !opts.body) return response({ activa: conversacionId, ids: [conversacionId], conversaciones: [], retencion: 30 });
  if (url.startsWith('/api/historial')) return response([]);
  if (url === '/api/config') return response({ ok: true });
  if (url === '/api/bitacora') return response({ verificacion: { valida: true, eventos: 0 }, eventos: [] });
  if (url === '/api/avisos') return response([]);
  if (url === '/api/confianza') return response({ ok: true });
  if (url === '/api/modelos') return { ok: false, status: 503, json: async () => ({ error: 'Ollama simulado no disponible' }) };
  return response({ ok: true });
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = (n = 3) => new Promise((resolve) => setTimeout(resolve, n * 25));
const mensajes = () => $('mensajes').textContent;

(async () => {
  await tick(8);

  /* ---- Comando local: eco del usuario, respuesta sin modelo ni historial ---- */
  const entrada = $('entrada');
  entrada.value = '/ayuda';
  $('btnEnviar').click();
  await tick(6);
  assert(mensajes().includes('/ayuda'), 'el comando se muestra como eco del usuario');
  assert(mensajes().includes('Comandos locales de Kori'), 'la respuesta del comando aparece en el chat');
  assert(mensajes().includes('no queda en el historial'), 'declara su límite honesto');
  assert.equal(llamadasChat.length, 0, 'un comando NUNCA va por /api/chat (no usa el modelo)');
  assert.equal(entrada.value, '', 'la entrada se limpia tras el comando');

  entrada.value = '/prueba';
  $('btnEnviar').click();
  await tick(6);
  assert(mensajes().includes('Cadena íntegra: 7 evento(s)'), 'la prueba se lee desde el chat');

  entrada.value = '/desplegar';
  $('btnEnviar').click();
  await tick(6);
  assert(mensajes().includes('No conozco ese comando'), 'comando desconocido responde con la lista');

  /* ---- Rutinas en Ajustes: alta, lista y baja ---- */
  $('btnAjustes').click();
  await tick(6);
  assert($('listaRutinas').textContent.includes('Sin rutinas todavía'), 'arranca con el estado vacío honesto');
  $('rutinaNombre').value = 'Pausa de ojos';
  $('rutinaHora').value = '11:00';
  $('rutinaTexto').value = 'Mira lejos 20 segundos';
  $('btnRutinaAgregar').click();
  await tick(6);
  assert.equal(rutinas.length, 1, 'el POST agregar llegó al servidor (stub)');
  assert($('listaRutinas').textContent.includes('Pausa de ojos'));
  assert($('listaRutinas').textContent.includes('todos los días'));
  assert.equal($('rutinasEstado').textContent, 'Rutina guardada.');
  const quitar = [...$('listaRutinas').querySelectorAll('button')].find((b) => b.textContent === 'Quitar');
  quitar.click();
  await tick(6);
  assert.equal(rutinas.length, 0, 'el POST quitar llegó al servidor (stub)');
  $('btnCerrarAjustes').click();

  /* ---- Mensaje normal sigue su curso (por /api/chat) ---- */
  entrada.value = 'hola Kori, ¿cómo estás?';
  $('btnEnviar').click();
  await tick(6);
  assert.equal(llamadasChat.length, 1, 'un mensaje normal SÍ va por /api/chat');

  console.log('OK: comandos locales del chat (eco, respuesta, desconocido, sin modelo) y rutinas (alta/lista/baja).');
  w.close();
})().catch((error) => { console.error(error); w.close(); process.exitCode = 1; });
