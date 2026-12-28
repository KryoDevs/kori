/* Prueba DOM de los paneles de Tutor, memoria de proyecto, flujo y transparencia. */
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

let modoTutor = false;
let idiomaRespuesta = 'es', detalleRespuesta = 'normal', falloPreferencias = false;
let perfilActual = 'desarrollo';
let mcpConectado = false;
w.confirm = () => true;
let flujo = { activo: false, sesion: null, historial: [] };
const requests = [];
const conversacionId = 'a'.repeat(32);
const proyecto = { id: 'p1', nombre: 'Demo local', ruta: '/tmp/demo', carpeta_ok: true, activo: true };
const estadoServidor = () => ({
  sin_internet: false, modo_tutor: modoTutor, idioma_respuesta: idiomaRespuesta, detalle_respuesta: detalleRespuesta, cerebro: 'local', usuario: 'Kryo', datos: '/tmp/kori-data',
  permisos: perfilActual, elegir_modelo: false, preguntar_modelo: true, buscar_web: false,
  local: { ok: true, modelo: 'qwen3:4b-instruct', modelo_presente: true, modelos: ['qwen3:4b-instruct'] },
  nube: { configurada: false, modelo: 'claude-haiku-5-5', modelos: ['claude-haiku-5-5'] },
  claude_code: { instalado: false }, proyecto_activo: 'p1', flujo,
  experto: { etiqueta: 'Combinado', modo: 'combinado', areas: [], catalogo: [] },
});
w.fetch = async (url, opts = {}) => {
  const body = JSON.parse(opts.body || '{}');
  requests.push([url, body]);
  if (url === '/api/estado') return { ok: true, json: async () => estadoServidor() };
  if (url === '/api/mcp') {
    if (opts.method === 'POST') {
      if (body.accion === 'conectar') mcpConectado = true;
      if (body.accion === 'desconectar') mcpConectado = false;
    }
    return { ok: true, json: async () => ({ servidores: [{ nombre: 'prueba', comando: 'python3',
      argumentos: ['tests/servidor_mcp_prueba.py'], conectado: mcpConectado,
      error: mcpConectado ? '' : 'sin iniciar',
      herramientas: mcpConectado ? [{ nombre: 'eco', descripcion: 'Devuelve el texto recibido.' },
        { nombre: 'suma', descripcion: 'Suma dos enteros.' }] : [] }], avisos: [], herramientas: mcpConectado ? 2 : 0 }) };
  }
  if (url === '/api/modelos') return { ok: false, status: 503, json: async () => ({ error: 'Ollama simulado no disponible' }) };
  if (url === '/api/capacidades') return { ok: true, json: async () => ({ perfil: perfilActual, sin_internet: false,
    herramientas: [{ nombre: 'ejecutar_comando', descripcion: 'Ejecuta un comando.', perfil_permite_base: perfilActual === 'desarrollo', confirmacion: 'si' },
      { nombre: 'probar_http', descripcion: 'Consulta HTTP.', perfil_permite_base: true, confirmacion: 'depende' }] }) };
  if (url === '/api/proyectos') return { ok: true, json: async () => [proyecto] };
  if (url === '/api/tareas') return { ok: true, json: async () => [] };
  if (url.startsWith('/api/conversaciones') && !opts.body) return { ok: true, json: async () => ({
    activa: conversacionId, ids: [conversacionId], conversaciones: [], retencion: 30,
  }) };
  if (url.startsWith('/api/historial')) return { ok: true, json: async () => [] };
  if (url === '/api/proyecto/memoria?id=p1') return { ok: true, json: async () => ({ texto: 'Usa pytest y mantiene compatibilidad.' }) };
  if (url === '/api/proyecto/memoria') return { ok: true, json: async () => ({ ok: true }) };
  if (url === '/api/config') {
    if (body.idioma_respuesta && falloPreferencias) return { ok: false, status: 400, json: async () => ({ error: 'No se pudo guardar' }) };
    if (body.idioma_respuesta) idiomaRespuesta = body.idioma_respuesta;
    if (body.detalle_respuesta) detalleRespuesta = body.detalle_respuesta;
    if (typeof body.modo_tutor === 'boolean') modoTutor = body.modo_tutor;
    if (body.permisos) perfilActual = body.permisos;
    return { ok: true, json: async () => ({ ok: true }) };
  }
  if (url === '/api/bitacora') return { ok: true, json: async () => ({
    verificacion: { valida: true, eventos: 2, ultimo_hash: 'a'.repeat(64) },
    eventos: [{ secuencia: 2, accion: 'turno_finalizado', utc: '2026-11-17T12:00:00Z', detalles: { cerebro: 'local' }, hash: 'b'.repeat(64) }],
  }) };
  if (url === '/api/flujo' && opts.method !== 'POST') return { ok: true, json: async () => flujo };
  if (url === '/api/flujo' && body.accion === 'iniciar') {
    flujo = { activo: true, sesion: { id: 'f1', proyecto_id: 'p1', proyecto: 'Demo local', objetivo: body.objetivo,
      fase: 'plan', archivos: [], pruebas: [], pruebas_validas: false }, historial: [] };
    return { ok: true, json: async () => flujo };
  }
  if (url === '/api/flujo' && body.accion === 'aprobar_plan') {
    flujo = { ...flujo, sesion: { ...flujo.sesion, fase: 'implementacion' } };
    return { ok: true, json: async () => flujo };
  }
  if (url === '/api/chat') {
    const eventos = [
      { t: 'tok', v: 'Plan: inspeccionar, cambiar y probar.' },
      { t: 'traza', transparencia: { servicio: 'Ollama local', modelo: 'qwen3:4b-instruct',
        datos: ['Procesamiento local.'], herramientas: [{ nombre: 'leer_archivo', resultado: 'correcto', argumentos: { ruta: 'app.py' } }],
        fuentes: [{ tipo: 'archivo', titulo: 'Demo local/app.py · líneas 1–3', ruta: 'app.py' }] } },
      { t: 'fin' },
    ];
    let i = 0;
    return { ok: true, body: { getReader: () => ({ read: async () => i >= eventos.length
      ? { done: true } : { done: false, value: new TextEncoder().encode(`${JSON.stringify(eventos[i++])}\n`) } }) } };
  }
  return { ok: true, json: async () => ({ ok: true }) };
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = () => new Promise((resolve) => setTimeout(resolve, 25));

(async () => {
  await tick(); await tick();

  $('btnAjustes').click(); await tick(); await tick();
  assert.equal($('ajIdiomaRespuesta').value, 'es');
  $('ajIdiomaRespuesta').value = 'en';
  $('ajDetalleRespuesta').value = 'breve';
  $('btnGuardarRespuesta').click(); await tick(); await tick();
  assert.equal(idiomaRespuesta, 'en');
  assert.equal(detalleRespuesta, 'breve');
  assert($('ajRespuestaEstado').textContent.includes('guardadas'));
  falloPreferencias = true;
  $('ajIdiomaRespuesta').value = 'pt';
  $('btnGuardarRespuesta').click(); await tick();
  assert.equal(idiomaRespuesta, 'en');
  assert.equal($('ajRespuestaEstado').className, 'aj-carga mal');
  assert.equal($('btnGuardarRespuesta').disabled, false);
  falloPreferencias = false;
  $('btnCerrarAjustes').click();

  // M4: sección Servidores MCP en Ajustes — conectar, listar y desconectar.
  $('btnAjustes').click(); await tick(); await tick(); await tick();
  assert($('mcpServidores').textContent.includes('prueba · sin conexión'));
  assert($('mcpServidores').textContent.includes('Último error: sin iniciar'));
  assert.equal(mcpConectado, false);
  $('mcpServidores').querySelector('button').click(); await tick(); await tick(); await tick();
  assert.equal(mcpConectado, true, 'el botón Conectar llama a /api/mcp');
  assert($('mcpServidores').textContent.includes('prueba · 2 herramienta(s)'));
  assert($('mcpServidores').textContent.includes('eco, suma'));
  assert($('mcpAvisos').textContent.includes('2 herramienta(s) MCP disponibles'));
  $('mcpServidores').querySelector('button').click(); await tick(); await tick(); await tick();
  assert.equal(mcpConectado, false, 'el botón Desconectar llama a /api/mcp');
  assert($('mcpServidores').textContent.includes('sin conexión'));
  $('btnCerrarAjustes').click();

  $('btnCapacidades').click(); await tick();
  assert($('dlgCapacidades').hasAttribute('open'));
  assert($('capLista').textContent.includes('ejecutar_comando'));
  assert($('capLista').textContent.includes('aprobación según la acción'));
  $('capPerfil').value = 'lectura';
  $('btnGuardarCapPerfil').click(); await tick(); await tick();
  assert.equal(perfilActual, 'lectura');
  assert($('capEstado').textContent.includes('lectura'));
  assert($('capLista').textContent.includes('Bloqueada con argumentos básicos'));
  $('btnCerrarCapacidades').click();
  $('btnTutor').click(); await tick(); await tick();
  assert.equal(modoTutor, true);
  assert.equal($('btnTutor').getAttribute('aria-pressed'), 'true');

  $('listaProyectos').querySelector('button.proyecto').click(); await tick();
  assert($('dlgProyecto').hasAttribute('open'));
  assert($('prMemoria').value.includes('pytest'));
  $('prMemoria').value = 'Usa Python 3.12 y pytest.';
  $('btnGuardarMemoria').click(); await tick();
  assert(requests.some(([url, body]) => url === '/api/proyecto/memoria' && body.proyecto_id === 'p1' && body.texto.includes('pytest')));

  $('btnTransparencia').click(); await tick();
  assert($('trVerificacion').textContent.includes('Cadena válida'));
  assert($('trEventos').textContent.includes('turno_finalizado'));

  $('btnCerrarTransparencia').click();
  $('btnFlujo').click(); await tick();
  $('flProyecto').value = 'p1'; $('flObjetivo').value = 'Agregar validación y pruebas.';
  $('btnFlujoIniciar').click(); await tick(); await tick(); await tick();
  assert(requests.some(([url, body]) => url === '/api/flujo' && body.accion === 'iniciar'));
  assert.equal(flujo.sesion.fase, 'plan');
  assert(!$('btnFlujoAprobar').hidden);
  assert($('mensajes').textContent.includes('Fuentes, herramientas y datos'));
  assert($('mensajes').textContent.includes('Demo local/app.py'));

  $('btnFlujo').click(); await tick();
  $('btnFlujoAprobar').click(); await tick();
  assert.equal(flujo.sesion.fase, 'implementacion');
  assert(!$('btnFlujoPruebas').hidden);

  console.log('OK: Modo Tutor, memoria por proyecto, panel de transparencia, aprobación de plan y fuentes en respuesta.');
  w.close();
})().catch((e) => { console.error(e); w.close(); process.exitCode = 1; });
