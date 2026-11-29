/* Prueba DOM para el mapa vivo, sus señales verificadas y la URL de salud optativa. */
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
Object.defineProperty(w.document, 'hidden', { configurable: true, value: false });
w.TextDecoder = TextDecoder;
w.TextEncoder = TextEncoder;

let proyectos = [
  { id: 'p1', nombre: 'Demo web', ruta: '/tmp/demo-web', descripcion: 'Aplicación de prueba', carpeta_ok: true,
    repo_git: true, rama: 'main', stack: ['Python', 'FastAPI'], reglas: 'KORI.md', tiene_notas: true,
    url_estado: 'http://127.0.0.1:3000/health', activo: true },
  { id: 'p2', nombre: 'Notas sin servicio', ruta: '', descripcion: '', carpeta_ok: false,
    repo_git: false, rama: '', stack: [], reglas: '', tiene_notas: false, url_estado: '', activo: false },
];
const peticiones = [];
let falloSalud = false;
let respuestaSaludForzada = null;
let aplazarProximaSalud = false;
let resolverSaludAplazada = null;
let falloListaProyectos = false;
const estadoServidor = () => ({
  sin_internet: false, modo_tutor: false, cerebro: 'local', usuario: 'Kryo', datos: '/tmp/kori-data',
  permisos: 'desarrollo', elegir_modelo: false, preguntar_modelo: false, buscar_web: false,
  local: { ok: true, modelo: 'qwen3:4b-instruct', modelo_presente: true, modelos: ['qwen3:4b-instruct'] },
  nube: { configurada: false, modelo: 'claude-haiku-5-5', modelos: ['claude-haiku-5-5'] },
  claude_code: { instalado: false }, proyecto_activo: 'p1', flujo: { activo: false },
  cowork: { activo: false, sesion_activa: '' },
  experto: { etiqueta: 'Combinado', modo: 'combinado', areas: [], catalogo: [] },
});
const respuesta = (datos, status = 200) => ({ ok: status < 400, status, json: async () => datos });
w.fetch = async (url, opciones = {}) => {
  const body = JSON.parse(opciones.body || '{}');
  peticiones.push([url, body]);
  if (url === '/api/estado') return respuesta(estadoServidor());
  if (url === '/api/proyectos' && opciones.method === 'POST') {
    proyectos = proyectos.map((p) => p.id === body.id ? { ...p, ...body } : p);
    return respuesta({ ok: true });
  }
  if (url === '/api/proyectos') {
    if (falloListaProyectos) throw new Error('No se pudo cargar la lista.');
    return respuesta(proyectos.map((p) => ({ ...p })));
  }
  if (url.startsWith('/api/proyectos/salud')) {
    const id = new URL(url, 'http://localhost').searchParams.get('id');
    const codigo = id === 'p1' ? 200 : 204;
    const resultado = { proyecto_id: id, url_configurada: true, conectado: true, saludable: true,
      codigo, estado: 'en_linea', host: '127.0.0.1', esquema: 'http', puerto: id === 'p1' ? 3000 : 4000,
      comprobado: '2026-11-17T12:00:00Z', detalle: `Respuesta HTTP ${codigo}.` };
    if (falloSalud) throw new Error('Kori no responde');
    if (aplazarProximaSalud) {
      aplazarProximaSalud = false;
      const resultadoAntiguo = { ...resultado, codigo: 503, saludable: false, estado: 'degradado',
        comprobado: '2026-11-17T12:01:00Z', detalle: 'Respuesta HTTP 503.' };
      return new Promise((resolve) => { resolverSaludAplazada = () => resolve(respuesta(resultadoAntiguo)); });
    }
    return respuesta(respuestaSaludForzada || resultado);
  }
  if (url === '/api/tareas') return respuesta([]);
  if (url.startsWith('/api/conversaciones') && !opciones.body) {
    return respuesta({ activa: 'a'.repeat(32), ids: [], conversaciones: [], retencion: 30 });
  }
  if (url.startsWith('/api/historial')) return respuesta([]);
  if (url === '/api/proyecto/memoria') return respuesta({ texto: '' });
  return respuesta({ ok: true });
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = (n = 2) => new Promise((resolve) => setTimeout(resolve, n * 25));

(async () => {
  await tick(5);
  $('tabMapa').click();
  await tick(5);
  assert.equal($('tabMapa').getAttribute('aria-selected'), 'true');
  assert.equal($('vistaMapa').hidden, false);
  assert.equal($('mensajes').hidden, true);
  assert.equal($('formChat').hidden, true);
  assert($('vistaMapa').classList.contains('mapa-entrada'), 'La entrada al mapa se anima al abrir la pestaña.');
  assert.equal($('mapaEscenario').getAttribute('tabindex'), '0');
  assert.equal($('mapaTitulo').textContent, 'Demo web');
  assert($('mapaServicioEstado').textContent.includes('En línea · HTTP 200'));
  assert.equal($('mapaNodoServicio').dataset.estado, 'ok');
  assert.equal($('mapaNodoCarpeta').dataset.estado, 'ok');
  assert.equal($('mapaNodoGit').dataset.estado, 'ok');
  assert.equal($('mapaNodoStack').dataset.estado, 'ok');
  assert.equal($('mapaNodoReglas').dataset.estado, 'ok');
  assert.equal($('mapaNodoMemoria').dataset.estado, 'ok');
  assert.equal($('mapaNodoFoco').dataset.estado, 'activo');
  assert(peticiones.some(([url]) => url === '/api/proyectos/salud?id=p1'));

  const botonSinServicio = [...$('listaMapaProyectos').querySelectorAll('.mapa-proyecto')]
    .find((boton) => boton.textContent.includes('Notas sin servicio'));
  assert(botonSinServicio);
  botonSinServicio.click();
  await tick(3);
  const botonSeleccionado = [...$('listaMapaProyectos').querySelectorAll('.mapa-proyecto')]
    .find((boton) => boton.textContent.includes('Notas sin servicio'));
  assert.equal(botonSeleccionado.getAttribute('aria-pressed'), 'true');
  assert.equal($('mapaTitulo').textContent, 'Notas sin servicio');
  assert($('mapaServicioEstado').textContent.includes('Sin URL de salud'));
  assert.equal($('mapaNodoServicio').dataset.estado, 'desconocido');
  assert(!peticiones.some(([url]) => url.includes('/api/proyectos/salud?id=p2')),
    'sin URL configurada no se debe sondear ni marcar el servicio como desconectado');

  $('btnMapaEditar').click();
  assert($('dlgProyecto').hasAttribute('open'));
  assert.equal($('prUrlEstado').value, '');
  $('prUrlEstado').value = 'http://127.0.0.1:4000/health?token=secreto-de-prueba';
  $('formProyecto').dispatchEvent(new w.Event('submit', { bubbles: true, cancelable: true }));
  await tick(6);
  assert(peticiones.some(([url, body]) => url === '/api/proyectos' && body.url_estado === 'http://127.0.0.1:4000/health?token=secreto-de-prueba'));
  assert(peticiones.some(([url]) => url === '/api/proyectos/salud?id=p2'));
  assert($('mapaServicioEstado').textContent.includes('En línea · HTTP 204'));
  assert($('mapaServicioDetalle').textContent.includes('http://127.0.0.1:4000/health'));
  assert(!$('mapaServicioDetalle').textContent.includes('secreto-de-prueba'), 'El mapa no debe exponer los parámetros de la URL.');

  respuestaSaludForzada = { proyecto_id: 'p2', url_configurada: true, conectado: true, saludable: true,
    codigo: 204, estado: 'en_linea', host: '127.0.0.1', esquema: 'http', puerto: 4000,
    comprobado: 'fecha-inválida', detalle: 'Respuesta incompleta.' };
  $('btnMapaRefrescar').click();
  await tick(4);
  assert($('mapaServicioEstado').textContent.includes('No verificado'));
  assert.notEqual($('mapaNodoServicio').dataset.estado, 'ok', 'Una respuesta mal formada no puede marcar el servicio como en línea.');
  respuestaSaludForzada = null;
  falloSalud = true;
  $('btnMapaRefrescar').click();
  await tick(4);
  assert($('mapaServicioEstado').textContent.includes('No verificado'));
  assert(!$('mapaServicioEstado').textContent.includes('En línea'));
  falloSalud = false;
  $('btnMapaRefrescar').click();
  await tick(4);
  assert($('mapaServicioEstado').textContent.includes('En línea · HTTP 204'));

  aplazarProximaSalud = true;
  $('btnMapaRefrescar').click();
  await tick(2);
  assert.equal($('btnMapaRefrescar').getAttribute('aria-busy'), 'true');
  assert($('mapaUltimaComprobacion').textContent.includes('Comprobando ahora'));
  $('tabProyectos').click();
  assert.equal($('btnMapaRefrescar').getAttribute('aria-busy'), 'false', 'Salir del mapa cancela visualmente el sondeo pendiente.');
  $('tabMapa').click();
  await tick(5);
  assert($('mapaServicioEstado').textContent.includes('En línea · HTTP 204'));
  assert.equal($('btnMapaRefrescar').getAttribute('aria-busy'), 'false');
  assert(resolverSaludAplazada, 'La petición antigua sigue en vuelo para comprobar la carrera.');
  resolverSaludAplazada();
  await tick(3);
  assert($('mapaServicioEstado').textContent.includes('En línea · HTTP 204'),
    'Una respuesta atrasada no puede sobrescribir el estado de la comprobación más reciente.');

  falloListaProyectos = true;
  w.document.dispatchEvent(new w.Event('visibilitychange'));
  await tick(4);
  assert($('mapaUltimaComprobacion').textContent.includes('No se pudo actualizar la lista de proyectos'));
  assert.equal($('mapaRefrescarTexto').textContent, 'Reintentar');
  assert.equal($('btnMapaRefrescar').disabled, false);
  falloListaProyectos = false;
  $('btnMapaRefrescar').click();
  await tick(5);
  assert.equal($('mapaRefrescarTexto').textContent, 'Revisar');
  assert($('mapaServicioEstado').textContent.includes('En línea · HTTP 204'));

  $('tabProyectos').click();
  assert.equal($('vistaMapa').hidden, true);
  assert.equal($('mensajes').hidden, false);
  assert.equal($('formChat').hidden, false);
  console.log('OK: mapa de proyectos, foco, señales locales, sonda HTTP opcional y cambio de URL de salud.');
  w.close();
})().catch((error) => { console.error(error); w.close(); process.exitCode = 1; });
