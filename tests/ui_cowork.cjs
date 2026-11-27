/* Prueba DOM del administrador, consentimiento cloud y flujo visible de Cowork. */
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

const roles = [
  { id: 'analista', nombre: 'Analista y planificador', descripcion: 'Descompone el objetivo.' },
  { id: 'especialista', nombre: 'Especialista y solucionador', descripcion: 'Desarrolla una propuesta.' },
  { id: 'revisor', nombre: 'Revisor crítico', descripcion: 'Busca errores.' },
  { id: 'sintesis', nombre: 'Coordinador y síntesis', descripcion: 'Integra resultados.' },
];
let agentes = [
  { id: 'analista', nombre: 'Analista', rol: 'analista', proveedor: 'local', modelo: '', enfoque: '' },
  { id: 'especialista', nombre: 'Especialista', rol: 'especialista', proveedor: 'local', modelo: '', enfoque: '' },
  { id: 'revisor', nombre: 'Revisor crítico', rol: 'revisor', proveedor: 'local', modelo: '', enfoque: '' },
];
const sessionId = 'a'.repeat(32);
let sesiones = [];
let detalle = null;
const requests = [];
const stateCowork = () => ({
  agentes, roles, sesiones, sesion_activa: '', modelos_locales: ['qwen3:4b-instruct', 'qwen2.5-coder:7b'],
  modelo_local_global: 'qwen3:4b-instruct', modelos_nube: ['claude-haiku-5-5', 'claude-sonnet-5-5'],
  modelo_nube_global: 'claude-haiku-5-5', nube_configurada: true, sin_internet: false,
  registro: '/tmp/kori/cowork.json', retencion: 30,
});
const estadoServidor = () => ({
  sin_internet: false, modo_tutor: false, cerebro: 'local', usuario: 'Kryo', datos: '/tmp/kori-data',
  permisos: 'desarrollo', elegir_modelo: false, preguntar_modelo: true, buscar_web: false,
  local: { ok: true, modelo: 'qwen3:4b-instruct', modelo_presente: true, modelos: ['qwen3:4b-instruct'] },
  nube: { configurada: true, modelo: 'claude-haiku-5-5', modelos: ['claude-haiku-5-5'] },
  claude_code: { instalado: false }, proyecto_activo: '', flujo: { activo: false, sesion: null, historial: [] },
  cowork: { activo: false, sesion_activa: '' },
  experto: { etiqueta: 'Combinado', modo: 'combinado', areas: [], catalogo: [] },
});
const respuesta = (data, status = 200) => ({ ok: status < 400, status, json: async () => data });
w.fetch = async (url, opts = {}) => {
  const body = JSON.parse(opts.body || '{}');
  requests.push([url, body, opts.method || 'GET']);
  if (url === '/api/estado') return respuesta(estadoServidor());
  if (url === '/api/proyectos') return respuesta([]);
  if (url === '/api/tareas') return respuesta([]);
  if (url === '/api/historial') return respuesta([]);
  if (url === '/api/cowork' && (opts.method || 'GET') === 'GET') return respuesta(stateCowork());
  if (url === `/api/cowork?id=${sessionId}`) return respuesta(detalle || { error: 'missing' });
  if (url === '/api/cowork' && body.accion === 'guardar_agentes') {
    agentes = body.agentes;
    return respuesta({ ok: true, agentes });
  }
  if (url === '/api/cowork' && body.accion === 'detener') return respuesta({ ok: true, mensaje: 'Detención solicitada.' });
  if (url === '/api/cowork' && body.accion === 'eliminar_sesion') {
    sesiones = sesiones.filter((s) => s.id !== body.id); detalle = null;
    return respuesta({ ok: true });
  }
  if (url === '/api/cowork' && body.accion === 'iniciar') {
    const pasos = agentes.map((a, i) => ({
      id: `step-${i + 1}`, agente_id: a.id, nombre: a.nombre, rol: a.rol,
      rol_nombre: roles.find((r) => r.id === a.rol).nombre, proveedor: a.proveedor,
      modelo: a.modelo || (a.proveedor === 'local' ? 'qwen3:4b-instruct' : 'claude-haiku-5-5'),
      estado: 'completado', inicio: '2026-11-17T12:00:00Z', fin: '2026-11-17T12:00:01Z', duracion_s: 1,
      sistema: `Instrucción privada para ${a.nombre}.`, entrada: `Objetivo: ${body.objetivo}; paso ${i + 1}.`,
      entrada_caracteres: 30, entrada_sha256: '1'.repeat(64), salida: `Salida de prueba ${i + 1}.`,
      salida_caracteres: 20, salida_sha256: '2'.repeat(64), metricas: { entrada_tokens: 10, salida_tokens: 20 },
    }));
    detalle = { id: sessionId, creado: '2026-11-17T12:00:00Z', actualizado: '2026-11-17T12:00:03Z',
      finalizado: '2026-11-17T12:00:03Z', estado: 'completado', objetivo: body.objetivo, pasos,
      resultado_sha256: '3'.repeat(64), error: '' };
    sesiones = [{ id: sessionId, creado: detalle.creado, estado: 'completado', objetivo: body.objetivo,
      pasos: pasos.map(({ sistema, entrada, salida, ...p }) => p) }];
    const eventos = [{ t: 'cowork_inicio', sesion_id: sessionId, total: agentes.length }];
    pasos.forEach((p, i) => {
      eventos.push({ t: 'cowork_agente_inicio', sesion_id: sessionId, paso_id: p.id, numero: i + 1,
        total: agentes.length, nombre: p.nombre, rol: p.rol_nombre, proveedor: p.proveedor, modelo: p.modelo,
        sistema: p.sistema, entrada: p.entrada, entrada_caracteres: p.entrada_caracteres,
        entrada_sha256: p.entrada_sha256 });
      if (i === 0) {
        eventos.push({ t: 'cowork_token', paso_id: p.id, v: 'Pensamiento provisional.' });
        eventos.push({ t: 'cowork_salida_reemplazada', paso_id: p.id, v: p.salida });
      } else eventos.push({ t: 'cowork_token', paso_id: p.id, v: p.salida });
      eventos.push({ t: 'cowork_agente_fin', sesion_id: sessionId, paso_id: p.id, estado: 'completado',
        salida: p.salida, salida_caracteres: p.salida_caracteres, salida_sha256: p.salida_sha256,
        duracion_s: p.duracion_s, metricas: p.metricas });
    });
    eventos.push({ t: 'cowork_fin', sesion_id: sessionId, estado: 'completado', resultado_sha256: detalle.resultado_sha256 });
    eventos.push({ t: 'fin' });
    let i = 0;
    return { ok: true, body: { getReader: () => ({ read: async () => i >= eventos.length
      ? { done: true } : { done: false, value: new TextEncoder().encode(`${JSON.stringify(eventos[i++])}\n`) } }) } };
  }
  if (url === '/api/bitacora') return respuesta({ verificacion: { valida: true, eventos: 0 }, eventos: [] });
  if (url === '/api/config') return respuesta({ ok: true });
  return respuesta({ ok: true });
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = () => new Promise((resolve) => setTimeout(resolve, 25));

(async () => {
  await tick(); await tick();
  $('btnCowork').click(); await tick(); await tick();
  assert($('dlgCowork').hasAttribute('open'));
  assert.equal($('coEquipo').querySelectorAll('.co-agente').length, 3);
  assert($('coRutaRegistro').textContent.includes('cowork.json'));

  $('coEquipo').querySelectorAll('.co-quitar')[2].click();
  assert.equal($('coEquipo').querySelectorAll('.co-agente').length, 2);
  $('btnCoworkGuardar').click(); await tick(); await tick();
  assert([...$('coEquipo').querySelectorAll('.co-quitar')].every((b) => b.disabled));
  $('btnCoworkAgregar').click();
  assert.equal($('coEquipo').querySelectorAll('.co-agente').length, 3);
  $('btnCoworkGuardar').click(); await tick(); await tick();
  assert.equal(agentes.length, 3);

  $('coProveedor1').value = 'anthropic';
  $('coProveedor1').dispatchEvent(new w.Event('change', { bubbles: true }));
  assert.equal($('coNubeCaja').hidden, false);
  assert($('coNubeCaja').textContent.includes('objetivo y el contexto'));
  $('coConfirmarNube').checked = true;
  $('coObjetivo').value = 'Revisa el diseño de una API con tres agentes.';
  $('coObjetivo').dispatchEvent(new w.Event('input', { bubbles: true }));
  assert.equal($('coConfirmarNube').checked, false, 'cambiar el objetivo invalida el consentimiento previo');
  $('coConfirmarNube').checked = true;
  $('coEnfoque1').value = 'Busca riesgos concretos.';
  $('coEnfoque1').dispatchEvent(new w.Event('input', { bubbles: true }));
  assert.equal($('coConfirmarNube').checked, false, 'cambiar el equipo invalida el consentimiento previo');
  $('btnCoworkGuardar').click(); await tick(); await tick();
  assert.equal(agentes[0].proveedor, 'anthropic');

  $('btnCoworkIniciar').click(); await tick();
  assert($('coError').textContent.includes('Confirma el envío'));
  assert(!requests.some(([url, body]) => url === '/api/cowork' && body.accion === 'iniciar'));

  $('coConfirmarNube').checked = true;
  $('btnCoworkIniciar').click();
  await tick(); await tick(); await tick(); await tick();
  assert(requests.some(([url, body]) => url === '/api/cowork' && body.accion === 'iniciar'
    && body.confirmar_nube === true));
  assert($('coPasos').textContent.includes('Anthropic API'));
  assert($('coPasos').textContent.includes('Ollama local'));
  assert(!$('coPasos').textContent.includes('Pensamiento provisional.'));
  assert($('coRegistroDetalle').textContent.includes('Instrucción privada para Analista'));
  assert($('coRegistroDetalle').textContent.includes('Salida de prueba 3.'));
  assert($('coHistorial').textContent.includes('Revisa el diseño'));
  assert(!$('btnCoworkEliminar').hidden);
  assert.equal($('coConfirmarNube').checked, false, 'el consentimiento se consume en la ejecución');
  const ejecucionesAntes = requests.filter(([url, body]) => url === '/api/cowork' && body.accion === 'iniciar').length;
  $('btnCoworkIniciar').click(); await tick();
  assert($('coError').textContent.includes('Confirma el envío'));
  assert.equal(requests.filter(([url, body]) => url === '/api/cowork' && body.accion === 'iniciar').length, ejecucionesAntes,
    'una nueva ejecución requiere una nueva confirmación');

  $('btnCoworkEliminar').click();
  assert($('btnCoworkEliminar').textContent.includes('Confirmar'));
  $('btnCoworkEliminar').click(); await tick(); await tick();
  assert(requests.some(([url, body]) => url === '/api/cowork' && body.accion === 'eliminar_sesion'));

  console.log('OK: Cowork administra agentes, exige consentimiento Anthropic, transmite pasos y conserva/elimina el registro local.');
  w.close();
})().catch((e) => { console.error(e); w.close(); process.exitCode = 1; });
