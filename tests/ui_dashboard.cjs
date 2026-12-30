/* Prueba DOM para el dashboard, estados de carga, acceso móvil y herramientas compactas. */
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
let mobile = false;
w.matchMedia = (query) => ({ matches: mobile && query.includes('max-width: 860px'), addEventListener() {}, removeEventListener() {} });
w.TextDecoder = TextDecoder;
w.TextEncoder = TextEncoder;
w.confirm = () => true;

let fallarTareas = true, fallarProyectos = true, fallarConversaciones = true;
let autocuidado = { reparaciones: [], avisos: [], sano: true };
let sandbox = { plataforma: 'linux', landlock_abi: 2, landlock_aplica: true, nivel_maximo: 'solo_lectura', nota: 'x' };
let mcp = { servidores: [], avisos: [], herramientas: 0 };
const hoy = new Date();
hoy.setMinutes(hoy.getMinutes() - hoy.getTimezoneOffset());
const fechaHoy = hoy.toISOString().slice(0, 10);
const manana = new Date(`${fechaHoy}T12:00:00`);
manana.setDate(manana.getDate() + 1);
const fechaManana = `${manana.getFullYear()}-${String(manana.getMonth() + 1).padStart(2, '0')}-${String(manana.getDate()).padStart(2, '0')}`;
const fechaMananaTexto = new Date(`${fechaManana}T12:00:00`).toLocaleDateString('es-CL', { day: 'numeric', month: 'short' });
let tareas = [
  { id: 1, titulo: 'Revisar el panel principal', vence: fechaHoy, prioridad: 'alta', proyecto: 'Kori', hecha: false },
  { id: 2, titulo: 'Preparar la siguiente mejora', vence: fechaManana, prioridad: 'media', proyecto: '', hecha: false },
];
const proyecto = { id: 'p1', nombre: 'Kori personal', descripcion: 'Interfaz y chat local', ruta: 'C:/Proyectos/kori', carpeta_ok: true, activo: true };
let conversaciones = [
  { id: 'c1', titulo: 'Dashboard de Kori', creada: '2026-12-17T10:00:00Z', actualizada: '2026-12-18T09:00:00Z', cantidad: 6, activa: true },
  { id: 'c2', titulo: 'Ajustes del chat', creada: '2026-12-15T09:00:00Z', actualizada: '2026-12-16T09:00:00Z', cantidad: 4, activa: false },
];
let activa = 'c1';
const estadoServidor = () => ({
  sin_internet: false, modo_tutor: false, cerebro: 'local', usuario: 'Kryo', datos: '/ruta/local',
  permisos: 'desarrollo', elegir_modelo: false, preguntar_modelo: false, buscar_web: false,
  local: { ok: true, modelo: 'qwen3:4b-instruct', modelo_presente: true, modelos: ['qwen3:4b-instruct'] },
  nube: { configurada: true, modelo: 'claude-haiku-5-5', modelos: ['claude-haiku-5-5'] },
  claude_code: { instalado: true }, proyecto_activo: 'p1', flujo: { activo: false, sesion: null, historial: [] },
  cowork: { activo: false, sesion_activa: '' },
  experto: { etiqueta: 'Combinado', modo: 'combinado', areas: [], catalogo: [] },
});
const response = (data, status = 200) => ({ ok: status < 400, status, json: async () => data });
w.fetch = async (url, opts = {}) => {
  const body = JSON.parse(opts.body || '{}');
  if (url === '/api/estado') return response(estadoServidor());
  if (url === '/api/autocuidado') return response(autocuidado);
  if (url === '/api/capacidades') return response({ perfil: 'desarrollo', sandbox });
  if (url === '/api/mcp') return response(mcp);
  if (url === '/api/tareas') return fallarTareas ? response({ error: 'fallo simulado' }, 503) : response(tareas);
  if (url === '/api/proyectos') return fallarProyectos ? response({ error: 'fallo simulado' }, 503) : response([proyecto]);
  if (url.startsWith('/api/conversaciones') && !opts.body) {
    if (fallarConversaciones) return response({ error: 'fallo simulado' }, 503);
    return response({ activa, ids: conversaciones.map((c) => c.id), conversaciones, retencion: 30 });
  }
  if (url === '/api/conversaciones' && body.accion === 'abrir') {
    activa = body.id;
    conversaciones = conversaciones.map((c) => ({ ...c, activa: c.id === activa }));
    return response({ activa, ids: conversaciones.map((c) => c.id), conversaciones, retencion: 30 });
  }
  if (url.startsWith('/api/historial')) return response(activa === 'c2'
    ? [{ role: 'user', content: 'Ajustes del chat', ctx: '' }, { role: 'assistant', content: 'Conversación reabierta correctamente.', cerebro: 'local' }]
    : []);
  if (url === '/api/config') return response({ ok: true });
  if (url === '/api/bitacora') return response({ verificacion: { valida: true, eventos: 0 }, eventos: [] });
  return response({ ok: true });
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = (n = 3) => new Promise((resolve) => setTimeout(resolve, n * 25));

(async () => {
  await tick(6);
  assert.equal($('inicioPendientes').textContent, '!');
  assert.equal($('inicioCantidadProyectos').textContent, '!');
  assert($('inicioListaConversaciones').textContent.includes('No se pudo cargar el historial'));
  assert.equal($('btnInicioReintentarTareas').hidden, false);
  assert.equal($('btnInicioReintentarConversaciones').hidden, false);
  assert.equal($('btnReintentarProyectos').hidden, false);

  fallarTareas = false; fallarProyectos = false; fallarConversaciones = false;
  $('btnInicioReintentarTareas').click();
  $('btnReintentarProyectos').click();
  $('btnInicioReintentarConversaciones').click();
  await tick(6);
  assert.equal($('inicioPendientes').textContent, '2');
  assert($('inicioListaTareas').textContent.includes('Revisar el panel principal'));
  assert($('inicioListaTareas').textContent.includes('Hoy'));
  assert($('inicioListaTareas').textContent.includes(fechaMananaTexto));
  assert.equal($('inicioCantidadProyectos').textContent, '1');
  assert.equal($('inicioProyecto').textContent, 'Kori personal');
  assert.equal($('inicioListaConversaciones').querySelectorAll('.inicio-conversacion').length, 2);

  mobile = true;
  $('btnInicioVerTareas').click();
  assert.equal($('panelTareas').hidden, false);
  assert($('lado').classList.contains('abierto'));
  assert.equal($('btnPanel').getAttribute('aria-expanded'), 'true');
  $('btnInicioListaProyectos').click();
  assert.equal($('panelProyectos').hidden, false);
  assert.equal($('panelTareas').hidden, true);

  const reciente = [...$('inicioListaConversaciones').querySelectorAll('button')]
    .find((button) => button.textContent.includes('Ajustes del chat'));
  reciente.click();
  await tick(6);
  assert($('mensajes').textContent.includes('Conversación reabierta correctamente.'));

  // Zonas plugables: siguiente tarea visible con datos reales.
  assert.equal($('zonaTarea').hidden, false, 'la zona muestra la siguiente tarea pendiente');
  assert.equal($('zonaTareaTexto').textContent, 'Revisar el panel principal');
  assert.equal($('zonaTareaFecha').textContent, 'Hoy');
  assert($('zonaZonas').contains($('zonaSpotify')), 'Spotify vive dentro del contenedor de zonas');

  // Salud del tablero: jaula, MCP y autocuidado con datos reales del stub.
  assert.equal($('inicioJaula').hidden, false, 'la jaula se anuncia con su nivel real');
  assert($('inicioJaulaDetalle').textContent.includes('solo lectura por kernel'));
  assert.equal($('inicioMcpResumen').hidden, true, 'sin servidores MCP la fila no se muestra');
  assert.equal($('inicioAutocuidado').hidden, true, 'sano: sin aviso de autocuidado');
  assert.equal($('inicioChipLocal').textContent, 'PERSONAL');
  mcp = { servidores: [{ nombre: 'prueba', conectado: true, herramientas: [] }], avisos: [], herramientas: 3 };
  autocuidado = { reparaciones: ['config.json estaba daniado'], avisos: [], sano: false };
  $('btnInicioReintentarTareas').click(); await tick(6);
  assert($('inicioMcpDetalle').textContent.includes('1 servidor(es) MCP · 3 herramienta(s)'));
  assert($('inicioAutocuidado').textContent.includes('reparó 1 cosa(s)'));
  $('inicioAutocuidado').click();
  assert($('dlgDiagnostico').hasAttribute('open'), 'el aviso de autocuidado abre Diagnóstico');
  $('btnCerrarDiagnostico').click();
  tareas = [];
  $('btnInicioReintentarTareas').click(); await tick(6);
  assert.equal($('zonaTarea').hidden, true, 'sin pendientes la zona se oculta sola');
  tareas = [{ id: 1, titulo: 'Revisar el panel principal', vence: fechaHoy, prioridad: 'alta', proyecto: 'Kori', hecha: false },
    { id: 2, titulo: 'Preparar la siguiente mejora', vence: fechaManana, prioridad: 'media', proyecto: '', hecha: false }];
  $('btnInicioReintentarTareas').click(); await tick(6);
  sandbox = { plataforma: 'win32', landlock_abi: 0, landlock_aplica: false, nivel_maximo: 'recursos', nota: 'x' };
  $('btnInicioReintentarTareas').click(); await tick(6);
  assert($('inicioJaulaDetalle').textContent.includes('recursos y arbol contenido'.replace('arbol', 'árbol')));

  $('menuHerramientas').querySelector('summary').click();
  assert.equal($('menuHerramientas').open, true);
  $('btnExperto').click();
  assert.equal($('menuHerramientas').open, false);
  assert.equal($('dlgExperto').hasAttribute('open'), true);
  $('btnCerrarExperto').click();

  console.log('OK: dashboard con tareas y conversaciones, estados vacíos/error, reintentos, acceso móvil y menú compacto.');
  w.close();
})().catch((error) => { console.error(error); w.close(); process.exitCode = 1; });
