/* El catálogo Git del chat muestra destino y aprobación sin ejecutar Git. */
const { JSDOM } = require('jsdom');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const dom = new JSDOM(fs.readFileSync(path.join(root, 'static/index.html'), 'utf8'), { url: 'http://localhost/', runScripts: 'outside-only' });
const w = dom.window, $ = id => w.document.getElementById(id);
w.HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', ''); };
w.HTMLDialogElement.prototype.close = function () { this.removeAttribute('open'); };
w.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
w.TextDecoder = TextDecoder; w.TextEncoder = TextEncoder;
const conversacionId = 'a'.repeat(32), decisiones = [];
let resolver;
const decision = new Promise(resolve => { resolver = resolve; });
const respuesta = datos => ({ ok: true, status: 200, json: async () => datos });
w.fetch = async (url, opts = {}) => {
  const body = JSON.parse(opts.body || '{}');
  if (url === '/api/estado') return respuesta({ cerebro: 'local', sin_internet: false, preguntar_modelo: false,
    local: { ok: true, modelo: 'qwen', modelo_presente: true }, nube: {}, claude_code: {}, experto: { modo: 'combinado', areas: [], catalogo: [] } });
  if (url === '/api/proyectos' || url === '/api/tareas' || url.startsWith('/api/historial')) return respuesta([]);
  if (url.startsWith('/api/conversaciones')) return respuesta({ activa: conversacionId, ids: [conversacionId], conversaciones: [], retencion: 30 });
  if (url === '/api/confirmar') { decisiones.push(body); resolver(); return respuesta({ ok: true }); }
  if (url === '/api/chat') {
    let indice = 0;
    const eventos = [
      { t: 'herr', id: 'herr-git', confirmacion_id: 'token-git', nombre: 'estado_git', confirmar: true,
        args: { detalle: 'diff', archivo: 'archivo.txt' }, detalle: { carpeta: '/repo/prueba', aviso: 'Git puede ejecutar filtros del repositorio.' } },
      { t: 'herr_fin', id: 'herr-git', ok: false, rechazada: true, salida: 'Rechazado.' }, { t: 'fin' },
    ];
    return { ok: true, body: { getReader: () => ({ read: async () => {
      if (indice === 1) await decision;
      if (indice >= eventos.length) return { done: true };
      return { done: false, value: new TextEncoder().encode(`${JSON.stringify(eventos[indice++])}\n`) };
    } }) } };
  }
  return respuesta({ ok: true });
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = () => new Promise(resolve => setTimeout(resolve, 30));
(async () => {
  await tick(); await tick();
  $('entrada').value = 'Revisa Git';
  $('formChat').dispatchEvent(new w.Event('submit', { bubbles: true, cancelable: true }));
  await tick(); await tick();
  const tarjeta = w.document.querySelector('.confirma');
  assert(tarjeta, 'Git requiere confirmación');
  assert.match(tarjeta.textContent, /repositorio Git/);
  assert.match(tarjeta.textContent, /\/repo\/prueba/);
  assert.match(tarjeta.textContent, /diff/);
  assert.match(tarjeta.textContent, /archivo\.txt/);
  assert.match(tarjeta.textContent, /ejecutar filtros/);
  assert.equal(decisiones.length, 0);
  [...tarjeta.querySelectorAll('button')].find(b => b.textContent === 'Rechazar').click();
  await tick();
  assert.equal(decisiones[0].id, 'token-git');
  assert.equal(decisiones[0].aprobado, false);
  console.log('OK: aprobación Git muestra destino y riesgo; rechazar no aprueba.'); w.close();
})().catch(error => { console.error(error); w.close(); process.exitCode = 1; });
