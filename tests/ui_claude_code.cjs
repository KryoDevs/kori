/* Prueba DOM de la selección Code y del puente de aprobación en el chat. */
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

let cerebro = 'local';
const confirmaciones = [];
const configuraciones = [];
const esperas = new Map();
for (const id of ['token-p1', 'token-p2']) {
  let resolver;
  const promesa = new Promise((resolve) => { resolver = resolve; });
  esperas.set(id, { promesa, resolver });
}
let chatBody;
const conversacionId = 'a'.repeat(32);
const estadoServidor = () => ({
  sin_internet: false, cerebro, usuario: 'Kryo', datos: '/tmp/kori-data', permisos: 'desarrollo',
  elegir_modelo: true, preguntar_modelo: true, buscar_web: true,
  local: { ok: true, modelo: 'qwen3:4b-instruct', modelo_presente: true, modelos: ['qwen3:4b-instruct'] },
  nube: { configurada: false, modelo: 'claude-haiku-5-5', modelos: ['claude-haiku-5-5'] },
  claude_code: { instalado: true }, proyecto_activo: 'p1',
  experto: { etiqueta: 'Combinado', modo: 'combinado', areas: [], catalogo: [] },
});
const modelos = {
  ok: true, instalados: [{ nombre: 'qwen3:4b-instruct', gb: 2.5, bytes: 100, parametros: '4B', herramientas: true, piensa: false, contexto_max: 8192 }],
  perfiles: [{ id: 'rapido', nombre: 'Rápido', modelo: 'qwen3:4b-instruct', contexto: 8192, desc: 'Local', instalado: true, ram_gb: 2.5 }],
  contextos: [8192], mantener_opciones: { '30m': '30 minutos' },
  actual: { modelo: 'qwen3:4b-instruct', contexto: 8192, hilos: 0, mantener: '30m', perfil: 'rapido' },
  nube: { configurada: false, actual: 'claude-haiku-5-5', modelos: [{ nombre: 'claude-haiku-5-5', nota: 'Haiku: rápido' }] },
  uso: [], carga: {}, descarga: {}, ram: null, hilos_max: 4, disco_libre_gb: 10,
};

w.fetch = async (url, opts = {}) => {
  const body = JSON.parse(opts.body || '{}');
  if (url === '/api/estado') return { ok: true, json: async () => estadoServidor() };
  if (url === '/api/proyectos') return { ok: true, json: async () => [{ id: 'p1', nombre: 'Demo', ruta: '/tmp/demo', carpeta_ok: true, activo: true }] };
  if (url === '/api/modelos') return { ok: true, json: async () => modelos };
  if (url === '/api/tareas') return { ok: true, json: async () => [] };
  if (url.startsWith('/api/conversaciones') && !opts.body) return { ok: true, json: async () => ({
    activa: conversacionId, ids: [conversacionId], conversaciones: [], retencion: 30,
  }) };
  if (url.startsWith('/api/historial')) return { ok: true, json: async () => [] };
  if (url === '/api/perfil') return { ok: true, json: async () => ({ texto: '' }) };
  if (url === '/api/skills') return { ok: true, json: async () => [] };
  if (url === '/api/config') {
    configuraciones.push(body);
    if (body.cerebro) cerebro = body.cerebro;
    return { ok: true, json: async () => ({ ok: true }) };
  }
  if (url === '/api/confirmar') {
    confirmaciones.push(body);
    esperas.get(body.id)?.resolver(body);
    return { ok: true, json: async () => ({ ok: true }) };
  }
  if (url === '/api/chat') {
    chatBody = body;
    let siguiente = 0;
    const eventos = [
      { t: 'herr', id: 'claude-p1', confirmacion_id: 'token-p1', nombre: 'claude_code_action', args: { tool_name: 'Bash', input: { command: 'npm test' } }, confirmar: true,
        detalle: { herramienta: 'Bash', carpeta: '/tmp/demo', riesgos: ['puede hacer cambios importantes'], riesgoso: true, aviso: 'Revísalo.' } },
      { t: 'herr_fin', id: 'claude-p1', ok: true, salida: 'Permiso concedido.' },
      { t: 'herr', id: 'claude-p2', confirmacion_id: 'token-p2', nombre: 'claude_code_action', args: { tool_name: 'Write', input: { file_path: 'salida.txt', content: 'contenido de prueba' } }, confirmar: true,
        detalle: { herramienta: 'Write', carpeta: '/tmp/demo', destino: '/tmp/demo/salida.txt' } },
      { t: 'herr_fin', id: 'claude-p2', ok: false, rechazada: true, salida: 'Kori rechazó esta acción.' },
      { t: 'tok', v: 'Claude Code continúa sin ejecutar la escritura rechazada.' },
      { t: 'fin' },
    ];
    const esperar = { 1: 'token-p1', 3: 'token-p2' };
    return {
      ok: true,
      body: { getReader: () => ({ read: async () => {
        if (siguiente >= eventos.length) return { done: true };
        const indice = siguiente++;
        const id = esperar[indice];
        if (id) await esperas.get(id).promesa;
        const bytes = new TextEncoder().encode(`${JSON.stringify(eventos[indice])}\n`);
        return { done: false, value: bytes };
      } }) },
    };
  }
  return { ok: true, json: async () => ({ ok: true }) };
};

w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = () => new Promise((resolve) => setTimeout(resolve, 25));

(async () => {
  await tick(); await tick();
  assert($('dlgInicio').hasAttribute('open'), 'selector inicial abierto');
  assert.equal($('inicioClaveSegura').checked, true, 'almacén seguro seleccionado por defecto');
  $('inicioNube').querySelector('.perfil').click();
  $('inicioClave').value = 'clave-de-prueba';
  $('btnEmpezar').click();
  await tick(); await tick();
  const configNube = configuraciones.find((c) => c.cerebro === 'nube');
  assert.equal(configNube.api_key, 'clave-de-prueba');
  assert.equal(configNube.guardar_clave_segura, true);
  $('dlgInicio').showModal();
  const tarjetaCode = $('inicioClaudeCode').querySelector('.perfil');
  assert(tarjetaCode.textContent.includes('Demo'));
  tarjetaCode.click();
  $('btnEmpezar').click();
  await tick(); await tick();
  assert.equal(cerebro, 'claude_code');
  assert(!$('dlgInicio').hasAttribute('open'));
  assert.equal($('cerClaudeCode').getAttribute('aria-pressed'), 'true');
  assert($('selModelo').hidden, 'el selector de modelos Ollama/Anthropic se oculta en Code');

  $('entrada').value = 'Ejecuta las pruebas';
  $('formChat').dispatchEvent(new w.Event('submit', { bubbles: true, cancelable: true }));
  await tick(); await tick();
  assert.equal(chatBody.cerebro, 'claude_code');
  assert(w.document.querySelector('.quien').textContent.includes('Claude Code'));

  let tarjeta = w.document.querySelector('.confirma');
  assert(tarjeta, 'la acción Bash se presenta en una tarjeta de Kori');
  assert(tarjeta.querySelector('h4').textContent.includes('Claude Code'));
  assert(tarjeta.textContent.includes('Bash'));
  assert(tarjeta.textContent.includes('npm test'));
  tarjeta.querySelector('.primario').click();
  await tick(); await tick();
  assert(w.document.querySelector('.confirma').textContent.includes('salida.txt'));
  tarjeta = w.document.querySelector('.confirma');
  assert(tarjeta.textContent.includes('Write'));
  assert(tarjeta.textContent.includes('contenido de prueba'));
  tarjeta.querySelectorAll('button')[1].click();
  await tick(); await tick();
  assert.deepEqual(confirmaciones, [
    { id: 'token-p1', aprobado: true, conversacion_id: conversacionId },
    { id: 'token-p2', aprobado: false, conversacion_id: conversacionId },
  ]);
  assert(w.document.querySelector('.mensajes').textContent.includes('Claude Code continúa sin ejecutar la escritura rechazada.'));
  console.log('OK: selección Claude Code, proyecto enfocado, permiso Bash aprobado y escritura rechazada desde Kori.');
  w.close();
})().catch((e) => { console.error(e); w.close(); process.exitCode = 1; });
