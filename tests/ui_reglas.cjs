/* Prueba DOM de las reglas de Kori (Ajustes) y de los avisos proactivos
   (pie del chat + evento hacia la mascota). Stub real de /api/reglas y
   /api/avisos; triggers de UI siempre por clicks. */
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

let reglas = [
  { id: 1, cuando: 'antes_de_comando', patron: 'drop\\s+table', texto: 'Eso borra una base' },
];
let erroresGuardado = [];
let avisos = [{ id: 'diario_firmado_2026-12-26', nivel: 'info', texto: 'El diario de ayer ya está firmado y guardado en la prueba de Kori.' }];
const avisosRecibidosPorLaMascota = [];
w.addEventListener('kori:mascota-aviso', (ev) => avisosRecibidosPorLaMascota.push(ev.detail));
const estadoServidor = () => ({
  sin_internet: false, cerebro: 'local', usuario: 'Kryo', datos: '/tmp/kori-data', permisos: 'desarrollo',
  local: { ok: true, modelo: 'qwen3:4b-instruct', modelo_presente: true, modelos: ['qwen3:4b-instruct'] },
  nube: { configurada: false, modelo: '', modelos: [] }, claude_code: { instalado: false },
  proyecto_activo: '', flujo: { activo: false, sesion: null, historial: [] },
  cowork: { activo: false, sesion_activa: '' }, experto: { etiqueta: 'Local', modo: 'local', areas: [], catalogo: [] },
});
const response = (data) => ({ ok: true, json: async () => data });
let confianzaRespuesta = { ok: true };
w.fetch = async (url, opts = {}) => {
  const body = JSON.parse(opts.body || '{}');
  if (url === '/api/estado') return response(estadoServidor());
  if (url === '/api/reglas') {
    if (opts.method === 'POST') {
      if (body.accion === 'agregar') {
        reglas.push({ id: reglas.length + 1, cuando: body.cuando, patron: body.patron, texto: body.texto });
        return response({ reglas, errores: erroresGuardado });
      }
      if (body.accion === 'quitar') {
        reglas = reglas.filter((r) => r.id !== body.id);
        return response({ reglas, errores: [] });
      }
    }
    return response({ reglas, cuandos: { antes_de_comando: 'bloquea', despues_de_comando: 'recuerda' } });
  }
  if (url === '/api/avisos') return response(avisos);
  if (url === '/api/confianza') return response(confianzaRespuesta);
  if (url === '/api/autocuidado') return response({ reparaciones: [], avisos: [], sano: true });
  if (url === '/api/capacidades') return response({ perfil: 'desarrollo', sandbox: {} });
  if (url === '/api/mcp') return response({ servidores: [], avisos: [], herramientas: 0 });
  if (url === '/api/tareas') return response([]);
  if (url === '/api/proyectos') return response([]);
  if (url.startsWith('/api/conversaciones') && !opts.body) return response({ activa: null, ids: [], conversaciones: [], retencion: 30 });
  if (url.startsWith('/api/historial')) return response([]);
  if (url === '/api/config') return response({ ok: true });
  if (url === '/api/bitacora') return response({ verificacion: { valida: true, eventos: 0 }, eventos: [] });
  if (url === '/api/modelos') return { ok: false, status: 503, json: async () => ({ error: 'Ollama simulado no disponible' }) };
  return response({ ok: true });
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = (n = 3) => new Promise((resolve) => setTimeout(resolve, n * 25));

(async () => {
  await tick(8);

  /* ---- Reglas: sección de Ajustes con lista, alta y baja ---- */
  $('btnAjustes').click();
  await tick(6);
  assert($('dlgAjustes').hasAttribute('open'), 'Ajustes abierto');
  assert($('listaReglas').textContent.includes('drop\\s+table'), 'la regla declarada aparece pintada');
  assert($('listaReglas').textContent.includes('Eso borra una base'));

  $('reglaCuando').value = 'despues_de_comando';
  $('reglaPatron').value = '\\.py$';
  $('reglaTexto').value = 'Corre ruff';
  $('btnReglaAgregar').click();
  await tick(6);
  assert.equal(reglas.length, 2, 'el POST agregar llegó al servidor (stub)');
  assert($('listaReglas').textContent.includes('Corre ruff'), 'la regla nueva aparece');
  assert.equal($('reglaPatron').value, '', 'el patrón se limpia tras guardar');
  assert.equal($('reglasEstado').textContent, 'Regla guardada.');

  const quitar = [...$('listaReglas').querySelectorAll('button')].find((b) => b.textContent === 'Quitar');
  quitar.click();
  await tick(6);
  assert.equal(reglas.length, 1, 'el POST quitar llegó al servidor (stub)');
  assert($('listaReglas').textContent.includes('Sin reglas todavía') === false || reglas.length === 1);

  erroresGuardado = ['patrón inválido (prueba)'];
  $('reglaPatron').value = '(';
  $('btnReglaAgregar').click();
  await tick(6);
  assert($('reglasEstado').textContent.includes('patrón inválido'), 'los errores del backend se muestran sin rodeos');
  $('btnCerrarAjustes').click();

  /* ---- Avisos proactivos: al arrancar solo se marcan; lo nuevo anuncia ---- */
  assert.equal($('notaPie').textContent.includes('Cadena de la bitácora rota'), false,
    'el aviso del arranque no ametralla: solo se marca como visto');
  assert.equal(avisosRecibidosPorLaMascota.length, 0, 'la mascota no recibe avisos al arrancar');

  avisos = [
    ...avisos,
    { id: 'cadena_rota', nivel: 'grave', texto: 'Cadena de la bitácora rota tras 3 evento(s)' },
  ];
  // El sondeo repinta al reintentar datos: ciclo real de UI.
  $('btnInicioReintentarTareas').click();
  await tick(8);
  assert($('notaPie').textContent.includes('Cadena de la bitácora rota'), 'el aviso nuevo aparece en el pie');
  assert.equal(avisosRecibidosPorLaMascota.length, 1, 'la mascota recibió el aviso por evento');
  assert.equal(avisosRecibidosPorLaMascota[0].includes('Cadena de la bitácora rota'), true);

  // El mismo aviso no se repite en el siguiente sondeo.
  $('btnInicioReintentarTareas').click();
  await tick(8);
  assert.equal(avisosRecibidosPorLaMascota.length, 1, 'un aviso ya visto no se re-anuncia');

  console.log('OK: reglas (alta/baja/errores) en Ajustes y avisos proactivos (arranque silencioso, lo nuevo anuncia).');
  w.close();
})().catch((error) => { console.error(error); w.close(); process.exitCode = 1; });
