/* Actualizaciones simuladas: estados del panel y del botón, sin red real. */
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
w.confirm = () => true;
const respuesta = data => ({ ok: true, status: 200, json: async () => data });
const espera = ms => new Promise(resolve => setTimeout(resolve, ms));

let modo = 'disponible';           // versión mostrada en la consulta a GitHub
let fase = 'inicial';              // inicial | descargando | lista | cerrando | reiniciada | aldia
let servidorVivo = false;
let exeModo = false;               // instalación del instalador (Kori.exe)
let conAsset = false;              // la release trae Kori-Setup publicado
let sinDatos = false;              // caché vacía: la consulta a GitHub aún no corrió
let edad = 3600;                   // segundos desde la última consulta
const peticiones = [];
const consulta = () => {
  if (sinDatos) return { disponible: null, actual: '1.0.5', ultima: '', url: '', instalador: '' };
  const base = modo === 'aldia'
    ? { disponible: false, actual: '1.0.5', ultima: 'v1.0.5', url: '' }
    : { disponible: true, actual: '1.0.5', ultima: 'v1.0.6', url: 'https://github.com/KryoDevs/kori/releases/tag/v1.0.6' };
  if (exeModo && conAsset && modo !== 'aldia') {
    return { ...base, instalador: { nombre: 'Kori-Setup-v1.0.6.exe',
      url: 'https://github.com/KryoDevs/kori/releases/download/v1.0.6/Kori-Setup-v1.0.6.exe',
      tamano: 41943040, digest: 'sha256:abc' } };
  }
  return { ...base, instalador: '' };
};
const descarga = () => {
  if (fase === 'descargando') return { estado: 'en_curso', fase: 'descargando', version: 'v1.0.6', bytes: 1048576, total: 4194304, error: '' };
  if (fase === 'lista') return { estado: 'lista', fase: 'verificada', version: 'v1.0.6', bytes: 4194304, total: 4194304, error: '', listo: true };
  if (fase === 'cerrando') return { estado: 'aplicando', fase: 'reiniciando', version: 'v1.0.6', error: '', listo: false };
  return { estado: 'inactivo', fase: '', version: '', bytes: 0, total: 0, error: '', listo: false };
};
const apiActualizacion = () => ({
  actual: '1.0.5', verificar: true, sin_internet: false, instalacion_fuente: !exeModo, congelado: exeModo,
  consulta: consulta(),
  consulta_edad_s: sinDatos ? null : edad,
  descarga: descarga(),
  listada: fase === 'lista' ? { de: '1.0.5', a: 'v1.0.6', bytes: 4194304, cuando: '2026-12-27T10:00:00', estado: 'lista' }
    : fase === 'cerrando' ? { de: '1.0.5', a: 'v1.0.6', bytes: 4194304, cuando: '2026-12-27T10:00:00', estado: 'aplicando' }
    : fase === 'reiniciada' ? { de: '1.0.5', a: 'v1.0.6', bytes: 4194304, cuando: '2026-12-27T10:00:00', estado: 'aplicada' }
    : {},
});
const estadoInfo = () => ({ cerebro: 'local', sin_internet: false, preguntar_modelo: false, version: '1.0.6',
  local: { ok: true, modelo: 'qwen', modelo_presente: true }, nube: {}, claude_code: {}, compatible: {},
  experto: { modo: 'combinado', areas: [], catalogo: [] } });

w.fetch = async (url, opciones = {}) => {
  const metodo = opciones.method || 'GET';
  if (url === '/api/actualizacion') {
    peticiones.push(`${metodo} ${url}`);
    if (metodo === 'POST') {
      const cuerpo = JSON.parse(opciones.body || '{}');
      peticiones.push(`accion:${cuerpo.accion}`);
      if (cuerpo.accion === 'buscar') { sinDatos = false; edad = 5; return respuesta({ consulta: consulta() }); }
      if (cuerpo.accion === 'descargar') { fase = 'descargando'; return respuesta({ descarga: descarga() }); }
      if (cuerpo.accion === 'aplicar') { fase = 'cerrando'; return respuesta({ iniciado: true, version: 'v1.0.6', mensaje: 'ok' }); }
    }
    return respuesta(apiActualizacion());
  }
  if (url === '/api/estado') {
    if (servidorVivo) return respuesta(estadoInfo());
    throw new Error('conexión perdida');
  }
  if (url === '/api/modelos') return respuesta({ ok: true, instalados: [], catalogo: [], perfiles: [], contextos: [8192],
    mantener_opciones: { '30m': '30 minutos' }, actual: { modelo: 'qwen', contexto: 8192, hilos: 0, mantener: '30m' },
    uso: [], carga: {}, descarga: { modelo: '', activa: false, estado: 'inactivo', completado: 0, total: 0, error: '' },
    ram: null, hilos_max: 4, disco_libre_gb: 30, nube: { modelos: [], actual: '', configurada: false }, compatible: {} });
  if (url === '/api/estado' || url === '/api/proyectos' || url === '/api/tareas' || url.startsWith('/api/historial')) return respuesta([]);
  if (url.startsWith('/api/conversaciones')) return respuesta({ activa: 'a'.repeat(32), ids: [], conversaciones: [], retencion: 30 });
  return respuesta({ ok: true });
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = () => new Promise(resolve => setTimeout(resolve, 40));
(async () => {
  $('btnAjustes').click(); await tick(); await tick();
  // 1) Disponible: texto, botón con versión y enlace a las notas
  assert.match($('ajActEstado').textContent, /Actualización disponible: v1\.0\.6/);
  assert.equal($('btnActualizarAhora').hidden, false);
  assert.equal($('btnActualizarAhora').textContent, 'Actualizar a v1.0.6');
  assert.equal($('ajActNotas').hidden, false);
  assert.match($('ajActNotas').href, /releases\/tag\/v1\.0\.6/);

  // 2) Actualizar → descarga en curso con barra de progreso
  $('btnActualizarAhora').click(); await tick();
  assert.ok(peticiones.includes('accion:descargar'));
  assert.equal($('ajActDescarga').hidden, false);
  assert.match($('ajActDescargaTxt').textContent, /Descargando v1\.0\.6/);
  assert.match($('ajActBarra').style.width, /%/);

  // 3) Descarga verificada: botón pasa a "Reiniciar y aplicar"
  fase = 'lista';
  $('btnBuscarActualizacion').click(); await tick(); await tick();
  assert.match($('ajActEstado').textContent, /Descarga verificada: v1\.0\.6/);
  assert.equal($('btnActualizarAhora').hidden, false);
  assert.equal($('btnActualizarAhora').textContent, 'Reiniciar y aplicar v1.0.6');

  // 4) Aplicar: confirma, pide aplicar y anuncia el cierre
  $('btnActualizarAhora').click(); await tick();
  assert.ok(peticiones.includes('accion:aplicar'));
  assert.match($('ajActEstado').textContent, /Cerrando Kori/);

  // 5) El servidor vuelve tras reiniciar (proceso nuevo: registro en "aplicada")
  servidorVivo = true;
  fase = 'reiniciada';
  await espera(2400); await tick();
  assert.match($('ajActEstado').textContent, /Kori actualizada a v1\.0\.6/);

  // 6) Al día: sin botón, mensaje claro
  modo = 'aldia';
  fase = 'aldia';
  $('btnBuscarActualizacion').click(); await tick(); await tick();
  assert.match($('ajActEstado').textContent, /Estás al día: 1\.0\.5/);
  assert.equal($('btnActualizarAhora').hidden, true);

  // 7) Modo instalador (Kori.exe) sin asset publicado: nota honesta y sin botón
  exeModo = true; conAsset = false;
  $('btnBuscarActualizacion').click(); await tick(); await tick();
  assert.equal($('ajActNotaFuente').hidden, false);
  assert.match($('ajActNotaFuente').textContent, /aún no trae instalador publicado/);
  assert.match($('ajActNotaFuente').textContent, /versión de código/);
  assert.equal($('btnActualizarAhora').hidden, true);

  // 8) Modo instalador con asset: botón de descargar instalador
  modo = 'disponible'; fase = 'inicial'; conAsset = true;
  $('btnBuscarActualizacion').click(); await tick(); await tick();
  assert.match($('ajActNotaFuente').textContent, /lo verifica \(SHA-256\)/);
  assert.equal($('btnActualizarAhora').hidden, false);
  assert.equal($('btnActualizarAhora').textContent, 'Descargar instalador v1.0.6');
  $('btnActualizarAhora').click(); await tick();
  assert.ok(peticiones.includes('accion:descargar'));
  assert.equal($('ajActDescarga').hidden, false);
  // 9) En vivo: caché vacía → consulta a GitHub automática sin pulsar el botón
  exeModo = false; conAsset = false; fase = 'inicial';
  sinDatos = true; edad = 3600;
  peticiones.length = 0;
  $('btnCerrarAjustes').click(); $('btnAjustes').click(); await tick(); await tick(); await tick();
  assert.ok(peticiones.some((p, i) => p === 'accion:buscar' && peticiones[i - 1] === 'POST /api/actualizacion'),
            'el panel consultó en vivo al detectar caché vacía');
  sinDatos = false; edad = 45;
  await tick(); await tick();
  assert.match($('ajActEstado').textContent, /consulta hace 1 min|consulta hace un momento/);
  assert.equal($('btnBuscarActualizacion').disabled, false);
  console.log('OK: panel de actualizaciones con botón sincronizado, búsqueda en vivo, progreso, aplicar y reconexión.');
  w.close();
})().catch(error => { console.error(error); w.close(); process.exitCode = 1; });
