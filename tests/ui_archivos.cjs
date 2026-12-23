/* Prueba DOM del flujo de biblioteca, búsqueda segura y adjuntos del chat. */
const { JSDOM } = require('jsdom');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const path = require('node:path');
const { TextEncoder, TextDecoder } = require('node:util');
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
const biblioteca = [];
const conversacionId = 'a'.repeat(32);
let chatBody;
let modoStream = 'fin';
const estado = {
  sin_internet: false, modo_tutor: false, cerebro: 'local', usuario: 'Kryo', datos: '/tmp/kori-data',
  permisos: 'desarrollo', elegir_modelo: false, preguntar_modelo: true, buscar_web: false,
  local: { ok: true, modelo: 'qwen3:4b-instruct', modelo_presente: true, modelos: ['qwen3:4b-instruct'] },
  nube: { configurada: false, modelo: 'claude-haiku-5-5', modelos: ['claude-haiku-5-5'] },
  claude_code: { instalado: false }, proyecto_activo: '', flujo: { activo: false },
  experto: { etiqueta: 'Combinado', modo: 'combinado', areas: [], catalogo: [] },
};
const proyecto = { id: 'p1', nombre: 'Demo', ruta: '/tmp/demo', carpeta_ok: true, activo: false };
w.fetch = async (url, opts = {}) => {
  const body = JSON.parse(opts.body || '{}');
  requests.push([url, body]);
  if (url === '/api/estado') return { ok: true, json: async () => estado };
  if (url === '/api/proyectos') return { ok: true, json: async () => [proyecto] };
  if (url === '/api/tareas') return { ok: true, json: async () => [] };
  if (url.startsWith('/api/conversaciones') && !opts.body) return { ok: true, json: async () => ({
    activa: conversacionId, ids: [conversacionId], conversaciones: [], retencion: 30,
  }) };
  if (url.startsWith('/api/historial')) return { ok: true, json: async () => [] };
  if (url === '/api/archivos' && opts.method !== 'POST') {
    return { ok: true, json: async () => ({ total: biblioteca.length, archivos: [...biblioteca] }) };
  }
  if (url === '/api/archivos' && opts.method === 'POST') {
    const id = `archivo-${biblioteca.length + 1}`.padEnd(32, '0');
    const cargado = { id, nombre: body.nombre, paginas: 1, caracteres: 80, creado: 1 };
    biblioteca.unshift(cargado);
    return { ok: true, json: async () => cargado };
  }
  if (url === '/api/archivos/buscar') return { ok: true, json: async () => ({
    ambito: 'biblioteca', metodo: 'FTS5 + conceptos técnicos', resultados: [
      { archivo: '<script>nombre.txt</script>', pagina: null, linea: 2, extracto: 'La autenticación comprueba la identidad.' },
    ],
  }) };
  if (url === '/api/chat') {
    chatBody = body;
    const eventos = modoStream === 'fin' ? ['{"t":"fin"}']
      : modoStream === 'error' ? ['{"t":"error","v":"falló"}', '{"t":"fin"}']
      : ['{"t":"tok","v":"Parcial"}'];
    let indice = 0;
    return { ok: true, body: { getReader: () => ({ read: async () => {
      if (indice >= eventos.length) return { done: true };
      return { done: false, value: new TextEncoder().encode(`${eventos[indice++]}\n`) };
    } }) } };
  }
  if (url === '/api/config') return { ok: true, json: async () => ({ ok: true }) };
  return { ok: true, json: async () => ({ ok: true }) };
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = () => new Promise((resolve) => setTimeout(resolve, 20));
const archivoFalso = (nombre, texto) => ({
  name: nombre,
  size: Buffer.byteLength(texto),
  arrayBuffer: async () => Uint8Array.from(Buffer.from(texto)).buffer,
});
const elegirArchivo = (input, file) => {
  Object.defineProperty(input, 'files', { configurable: true, value: [file] });
  input.dispatchEvent(new w.Event('change', { bubbles: true }));
};
const soltarArchivo = (file) => {
  const form = $('formChat');
  const arrastre = new w.Event('dragover', { bubbles: true, cancelable: true });
  Object.defineProperty(arrastre, 'dataTransfer', { value: { types: ['Files'], files: [] } });
  form.dispatchEvent(arrastre);
  assert(arrastre.defaultPrevented);
  assert(form.classList.contains('soltando-archivos'));
  const suelta = new w.Event('drop', { bubbles: true, cancelable: true });
  Object.defineProperty(suelta, 'dataTransfer', { value: { files: [file] } });
  form.dispatchEvent(suelta);
  assert(suelta.defaultPrevented);
  assert(!form.classList.contains('soltando-archivos'));
};

(async () => {
  await tick(); await tick();
  $('btnAbrirArchivos').click(); await tick();
  assert($('dlgArchivos').hasAttribute('open'));
  $('archivosConsulta').value = 'login';
  $('formBuscarArchivos').dispatchEvent(new w.Event('submit', { bubbles: true, cancelable: true }));
  await tick();
  assert($('archivosResultados').textContent.includes('<script>nombre.txt</script>'));
  assert.equal($('archivosResultados').querySelector('script'), null, 'nombres y extractos se pintan como texto, no como HTML');

  elegirArchivo($('archivosSubir'), archivoFalso('bibliografia.bib', '@book{router, title={OSPF}}'));
  await tick(); await tick();
  assert(requests.some(([url, body]) => url === '/api/archivos' && body.nombre === 'bibliografia.bib'));
  assert($('archivosBiblioteca').textContent.includes('bibliografia.bib'));

  const docCarpeta = { ...archivoFalso('archivo.py', 'def login(): pass'), webkitRelativePath: 'Proyecto/src/archivo.py' };
  const secreto = { ...archivoFalso('.env', 'TOKEN=privado'), webkitRelativePath: 'Proyecto/.env' };
  const binario = { ...archivoFalso('app.exe', 'binario'), webkitRelativePath: 'Proyecto/app.exe' };
  Object.defineProperty($('carpetaSubir'), 'files', { configurable: true, value: [docCarpeta, secreto, binario] });
  $('carpetaSubir').dispatchEvent(new w.Event('change', { bubbles: true }));
  await tick(); await tick();
  assert(requests.some(([url, body]) => url === '/api/archivos' && body.ruta_relativa === 'Proyecto/src/archivo.py'));
  assert(!requests.some(([url, body]) => url === '/api/archivos' && (body.nombre === '.env' || body.nombre === 'app.exe')));
  assert($('archivosCargaEstado').textContent.includes('Omitidos por formato o privacidad: 2'));

  elegirArchivo($('archivoChat'), archivoFalso('pauta.txt', 'La pauta pide explicar autenticación.'));
  await tick(); await tick();
  assert($('adjuntosPendientes').textContent.includes('pauta.txt'));
  $('entrada').value = 'Resume el documento';
  $('formChat').dispatchEvent(new w.Event('submit', { bubbles: true, cancelable: true }));
  await tick(); await tick(); await tick();
  assert.equal(chatBody.texto, 'Resume el documento');
  assert.equal(chatBody.archivos.length, 1);
  assert(chatBody.archivos[0].startsWith('archivo-'));
  assert($('mensajes').textContent.includes('pauta.txt'));
  assert.equal($('adjuntosPendientes').children.length, 0, 'se limpian del borrador cuando termina el turno');

  soltarArchivo(archivoFalso('solo-adjunto.txt', 'Documento adjunto sin mensaje escrito.'));
  await tick(); await tick();
  $('formChat').dispatchEvent(new w.Event('submit', { bubbles: true, cancelable: true }));
  await tick(); await tick(); await tick();
  assert.equal(chatBody.texto, 'Revisa los archivos adjuntos y ayúdame con su contenido.');
  assert.equal(chatBody.archivos.length, 1, 'un archivo se puede enviar sin texto escrito');
  assert.equal($('adjuntosPendientes').children.length, 0);

  elegirArchivo($('archivoChat'), archivoFalso('reintentar.txt', 'Texto para volver a enviar tras un corte.'));
  await tick(); await tick();
  modoStream = 'sin-fin';
  $('entrada').value = 'Resume el archivo';
  $('formChat').dispatchEvent(new w.Event('submit', { bubbles: true, cancelable: true }));
  await tick(); await tick(); await tick();
  assert.equal($('adjuntosPendientes').children.length, 1, 'un corte sin evento fin conserva el adjunto');
  assert($('notaPie').textContent.includes('El mensaje realmente enviado y sus adjuntos quedaron restaurados'));

  modoStream = 'error';
  $('formChat').dispatchEvent(new w.Event('submit', { bubbles: true, cancelable: true }));
  await tick(); await tick(); await tick();
  assert.equal($('adjuntosPendientes').children.length, 1, 'un error del modelo conserva el adjunto para reintentar');
  modoStream = 'fin';
  $('formChat').dispatchEvent(new w.Event('submit', { bubbles: true, cancelable: true }));
  await tick(); await tick(); await tick();
  assert.equal($('adjuntosPendientes').children.length, 0, 'se retira al completarse un reintento');
  assert(requests.some(([url]) => url === '/api/archivos/buscar'));
  console.log('OK: biblioteca local, búsqueda segura, adjuntos solo/mixtos y reintentos.');
  w.close();
})().catch((e) => { console.error(e); w.close(); process.exitCode = 1; });
