/* Regresiones DOM para respuestas fuera de orden, adjuntos en curso y borradores asíncronos. */
const { JSDOM } = require('jsdom');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const path = require('node:path');
const { TextEncoder, TextDecoder } = require('node:util');
const root = path.resolve(__dirname, '..');

function crearDOM() {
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
  return { dom, w, $ };
}

const response = (data, status = 200) => ({ ok: status < 400, status, json: async () => data });
const estadoServidor = () => ({
  sin_internet: false, modo_tutor: false, cerebro: 'local', usuario: 'Kryo', datos: '/tmp/kori-data',
  permisos: 'desarrollo', elegir_modelo: false, preguntar_modelo: false, buscar_web: false,
  local: { ok: true, modelo: 'qwen3:4b-instruct', modelo_presente: true, modelos: ['qwen3:4b-instruct'] },
  nube: { configurada: false, modelo: 'claude-haiku-5-5', modelos: ['claude-haiku-5-5'] },
  claude_code: { instalado: false }, proyecto_activo: '', flujo: { activo: false },
  cowork: { activo: false, sesion_activa: '' },
  experto: { etiqueta: 'Combinado', modo: 'combinado', areas: [], catalogo: [] },
});
const tick = (n = 2) => new Promise((resolve) => setTimeout(resolve, 20 * n));

async function probarRespuestasFueraDeOrden() {
  const { dom, w, $ } = crearDOM();
  const idA = 'a'.repeat(32), idB = 'b'.repeat(32);
  let activo = idA, llamadasListado = 0, liberarListadoAntiguo;
  const sesiones = [
    { id: idA, titulo: 'Conversación A', actualizada: '2026-11-17T12:00:00Z', cantidad: 2, activa: true },
    { id: idB, titulo: 'Conversación B', actualizada: '2026-11-16T12:00:00Z', cantidad: 2, activa: false },
  ];
  w.fetch = async (url, opts = {}) => {
    const body = JSON.parse(opts.body || '{}');
    if (url === '/api/estado') return response(estadoServidor());
    if (url === '/api/proyectos') return response([]);
    if (url === '/api/tareas') return response([]);
    if (url.startsWith('/api/conversaciones') && !opts.body) {
      llamadasListado += 1;
      if (llamadasListado === 3) {
        return new Promise((resolve) => {
          liberarListadoAntiguo = () => resolve(response({
            activa: idA, seleccion_valida: true, ids: [idA, idB],
            conversaciones: sesiones.map((c) => ({ ...c, activa: c.id === idA })), retencion: 30,
          }));
        });
      }
      const solicitada = new URL(url, 'http://localhost').searchParams.get('activa') || activo;
      return response({
        activa: solicitada, seleccion_valida: true, ids: [idA, idB],
        conversaciones: sesiones.map((c) => ({ ...c, activa: c.id === solicitada })), retencion: 30,
      });
    }
    if (url === '/api/conversaciones' && body.accion === 'abrir') {
      activo = body.id;
      return response({ activa: activo, ids: [idA, idB],
        conversaciones: sesiones.map((c) => ({ ...c, activa: c.id === activo })), retencion: 30 });
    }
    if (url.startsWith('/api/historial')) {
      const id = new URL(url, 'http://localhost').searchParams.get('id');
      return response(id === idB
        ? [{ role: 'user', content: 'Texto privado de B', id: 'c'.repeat(32) },
          { role: 'assistant', content: 'Respuesta privada de B' }]
        : [{ role: 'user', content: 'Texto privado de A', id: 'd'.repeat(32) },
          { role: 'assistant', content: 'Respuesta privada de A' }]);
    }
    return response({ ok: true });
  };
  w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
  w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
  await tick(5);
  assert.equal(w.sessionStorage.getItem('kori-conversacion-v1'), idA);

  $('btnHistorial').click();
  await tick(3);
  $('btnCerrarHistorial').click();
  $('btnHistorial').click();
  await tick(2);
  assert.equal(typeof liberarListadoAntiguo, 'function', 'el listado viejo queda pendiente');
  const botonB = [...$('listaConversaciones').querySelectorAll('.conversacion-abrir')]
    .find((boton) => boton.textContent.includes('Conversación B'));
  assert(botonB);
  botonB.click();
  await tick(5);
  assert.equal(w.sessionStorage.getItem('kori-conversacion-v1'), idB);
  assert($('mensajes').textContent.includes('Respuesta privada de B'));

  liberarListadoAntiguo();
  await tick(3);
  assert.equal(w.sessionStorage.getItem('kori-conversacion-v1'), idB,
    'una respuesta antigua del historial no debe volver a seleccionar A');
  assert($('mensajes').textContent.includes('Respuesta privada de B'));
  dom.window.close();
}

function archivoFalso(nombre, texto) {
  const bytes = new TextEncoder().encode(texto);
  return { name: nombre, size: bytes.length, arrayBuffer: async () => bytes.buffer };
}

async function probarAdjuntosYRestauracionAsincrona() {
  const { dom, w, $ } = crearDOM();
  const id = 'e'.repeat(32);
  const archivos = [
    { id: 'archivo-original', nombre: 'original.txt', paginas: 1 },
    { id: 'archivo-posterior', nombre: 'posterior.txt', paginas: 1 },
  ];
  w.sessionStorage.setItem('kori-conversacion-v1', id);
  w.sessionStorage.setItem(`kori-borrador-v1:${id}`, JSON.stringify({ texto: 'Turno enviado', archivos: ['archivo-original'] }));
  let liberarSubida, notificarSubida, liberarLista, notificarLista, notificarChat, liberarChat;
  let llamadasArchivos = 0;
  const subidaIniciada = new Promise((resolve) => { notificarSubida = resolve; });
  const listaIniciada = new Promise((resolve) => { notificarLista = resolve; });
  const chatIniciado = new Promise((resolve) => { notificarChat = resolve; });
  const requests = [];
  w.fetch = async (url, opts = {}) => {
    const body = JSON.parse(opts.body || '{}');
    requests.push([url, body, opts.method || 'GET']);
    if (url === '/api/estado') return response(estadoServidor());
    if (url === '/api/proyectos') return response([]);
    if (url === '/api/tareas') return response([]);
    if (url.startsWith('/api/conversaciones') && !opts.body) return response({
      activa: id, seleccion_valida: true, ids: [id], conversaciones: [], retencion: 30,
    });
    if (url === `/api/historial?id=${id}`) return response([]);
    if (url === '/api/archivos' && opts.method === 'POST') {
      notificarSubida();
      return new Promise((resolve) => {
        liberarSubida = () => resolve(response({ id: 'archivo-posterior', nombre: body.nombre, paginas: 1 }));
      });
    }
    if (url === '/api/archivos') {
      llamadasArchivos += 1;
      if (llamadasArchivos === 2) {
        notificarLista();
        return new Promise((resolve) => { liberarLista = () => resolve(response({ archivos })); });
      }
      return response({ archivos });
    }
    if (url === '/api/chat') {
      return new Promise((resolve) => {
        notificarChat();
        liberarChat = () => resolve({ ok: true, body: { getReader: () => ({ read: async () => ({ done: true }) }) } });
      });
    }
    return response({ ok: true });
  };
  w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
  w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
  await tick(5);
  assert.equal($('entrada').value, 'Turno enviado');
  assert($('adjuntosPendientes').textContent.includes('original.txt'));

  $('formChat').dispatchEvent(new w.Event('submit', { bubbles: true, cancelable: true }));
  await chatIniciado;
  $('entrada').value = 'Borrador posterior';
  $('entrada').dispatchEvent(new w.Event('input', { bubbles: true }));
  Object.defineProperty($('archivoChat'), 'files', { configurable: true,
    value: [archivoFalso('posterior.txt', 'Este borrador no debe perderse.')] });
  $('archivoChat').dispatchEvent(new w.Event('change', { bubbles: true }));
  await subidaIniciada;
  assert.equal($('btnEnviar').disabled, true, 'el envío se bloquea durante la subida del adjunto');
  $('btnNueva').click(); await tick();
  assert(!requests.some(([url, body, method]) => url === '/api/conversaciones' && method === 'POST' && body.accion === 'nueva'),
    'no se puede cambiar de conversación mientras el adjunto se procesa');
  liberarSubida();
  await tick(4);
  assert($('adjuntosPendientes').textContent.includes('posterior.txt'));
  assert.equal($('entrada').value, 'Borrador posterior');

  liberarChat();
  await tick(5);
  const recuperar = [...$('mensajes').querySelectorAll('button')]
    .find((boton) => boton.textContent === 'Recuperar el mensaje enviado');
  assert(recuperar, 'un turno incompleto permite recuperar el texto realmente enviado');
  recuperar.click();
  assert.equal($('entrada').value, 'Turno enviado');
  assert($('adjuntosPendientes').textContent.includes('original.txt'));
  const restaurar = [...$('notaPie').querySelectorAll('button')]
    .find((boton) => boton.textContent === 'Restaurar el borrador guardado');
  assert(restaurar, 'el borrador posterior queda reservado aparte');

  restaurar.click();
  await listaIniciada;
  $('entrada').value = 'Texto escrito durante la restauración';
  $('entrada').dispatchEvent(new w.Event('input', { bubbles: true }));
  liberarLista();
  await tick(3);
  assert.equal($('entrada').value, 'Texto escrito durante la restauración',
    'la respuesta tardía de la biblioteca no pisa texto nuevo');
  assert($('adjuntosPendientes').textContent.includes('original.txt'),
    'la respuesta tardía no mezcla adjuntos con el borrador actual');
  assert(!$('adjuntosPendientes').textContent.includes('posterior.txt'));
  dom.window.close();
}

(async () => {
  await probarRespuestasFueraDeOrden();
  await probarAdjuntosYRestauracionAsincrona();
  console.log('OK: respuestas fuera de orden, cambios de conversación y adjuntos/borradores durante operaciones asíncronas.');
})().catch((error) => { console.error(error); process.exitCode = 1; });
