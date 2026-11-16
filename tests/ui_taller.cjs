/* Prueba DOM del taller con API simulada: no equivale a una prueba en navegador. */
const { JSDOM } = require('jsdom');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const dom = new JSDOM(fs.readFileSync(path.join(root, 'static/index.html'), 'utf8'), { url: 'http://localhost/', runScripts: 'outside-only' });
const w = dom.window, $ = (id) => w.document.getElementById(id);
w.HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', ''); };
w.HTMLDialogElement.prototype.close = function () { this.removeAttribute('open'); };
let versiones = [], requests = [], creado = false;
w.fetch = async (url, opts = {}) => {
  const a = JSON.parse(opts.body || '{}'); requests.push([url, a]);
  let d = {};
  if (url === '/api/estado') d = { permisos: 'desarrollo', sin_internet: false, salud_ia: {} };
  else if (a.accion === 'listar') d = { trabajos: creado ? [{ id: 't1', nombre: 'OSPF' }] : [], plantillas: [], capacidades: { pdf: false } };
  else if (a.accion === 'crear') { creado = true; d = { id: 't1' }; }
  else if (a.accion === 'abrir') d = { nombre: 'OSPF', brief: '{}', fuentes: [], versiones: versiones.map((v) => ({ id: v.id, creado: 1, resumen: v.contenido })), revision: null };
  else if (a.accion === 'versionar') { d = { id: `v${versiones.length + 1}` }; versiones.unshift({ ...d, contenido: a.contenido }); }
  else if (a.accion === 'contenido') d = { texto: versiones.find((v) => v.id === a.version).contenido, siguiente: null, campos: {}, plantilla: '' };
  else if (a.accion === 'comparar') d = { diff: '-Original\n+Corregido' };
  else if (a.accion === 'buscar') d = { resultados: [{ archivo: '<script>no ejecutar</script>', extracto: 'OSPF' }] };
  return { ok: true, json: async () => d };
};
w.eval(fs.readFileSync(path.join(root, 'static/taller.js'), 'utf8'));
const tick = () => new Promise((resolve) => setTimeout(resolve, 15));
(async () => {
  $('btnTaller').click(); await tick(); assert($('dlgTaller').hasAttribute('open'));
  $('tlNombre').value = 'OSPF'; $('tlTema').value = 'Vecinos';
  $('tlNuevo').dispatchEvent(new w.Event('submit', { cancelable: true })); await tick();
  assert.equal($('tlTrabajos').value, 't1');
  $('tlEditor').value = '# Informe\nOriginal'; $('tlGuardar').click(); await tick();
  assert.equal($('tlVersiones').value, 'v1');
  $('tlEditor').value = '# Informe\nCorregido'; $('tlGuardar').click(); await tick();
  assert.equal($('tlVersiones').value, 'v2'); assert.equal(versiones.length, 2);
  $('tlComparar').click(); await tick(); assert($('tlResultados').textContent.includes('+Corregido'));
  $('tlConsulta').value = 'OSPF'; $('tlBuscar').dispatchEvent(new w.Event('submit', { cancelable: true })); await tick();
  assert($('tlResultados').textContent.includes('<script>')); assert.equal($('tlResultados').querySelector('script'), null);
  let enviado = ''; w.addEventListener('kori:enviar', (e) => { enviado = e.detail; });
  $('tlRedactar').click(); assert(enviado.includes('t1')); assert(enviado.includes('No inventes'));
  $('tlOffline').checked = true; $('tlPermisos').value = 'documentos'; $('tlPrivacidad').click(); await tick();
  assert(requests.some(([url, a]) => url === '/api/config' && a.sin_internet === true && a.permisos === 'documentos'));
  console.log('OK: DOM del taller, expedientes, versiones, diff, escape de fuentes y privacidad.');
  w.close();
})().catch((e) => { console.error(e); w.close(); process.exitCode = 1; });
