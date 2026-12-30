/* Prueba DOM de La prueba de Kori: zona de confianza, diálogo con la
   cadena verificable y el diario de días. Stub de /api/confianza real. */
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
w.matchMedia = (query) => ({ matches: false, addEventListener() {}, removeEventListener() {} });
w.TextDecoder = TextDecoder;
w.TextEncoder = TextEncoder;
w.confirm = () => true;

const sandbox = { plataforma: 'linux', landlock_abi: 2, landlock_aplica: true, nivel_maximo: 'solo_lectura', nota: 'x' };
let autocuidado = { reparaciones: [], avisos: [], sano: true };
let confianza = {
  version: '1.0.10', generado: '2026-12-27T10:00:00',
  verificacion: { valida: true, eventos: 3, ultimo_hash: 'abc123def456', error: '' },
  resumen: { total: 3, archivos: ['bitacora.jsonl'], danados: [], por_accion: { comando_ejecutado: 2, chat_respuesta: 1 }, rechazos: 1, errores: 0, auto_aprobadas: 0 },
  sandbox,
  diario: {
    dias: [
      { fecha: '2026-12-26', archivo: '2026-12-26.md', eventos: 9, contenido: '# Kori · 2026-12-26\n\nEventos en la bitácora: 9' },
      { fecha: '2026-12-25', archivo: '2026-12-25.md', eventos: 5, contenido: '# Kori · 2026-12-25\n\nEventos en la bitácora: 5' },
    ], total: 2,
  },
  avisos: [],
};
const estadoServidor = () => ({
  sin_internet: false, cerebro: 'local', usuario: 'Kryo', datos: '/ruta/local', permisos: 'desarrollo',
  local: { ok: true, modelo: 'qwen3:4b-instruct', modelo_presente: true, modelos: ['qwen3:4b-instruct'] },
  nube: { configurada: false, modelo: '', modelos: [] }, claude_code: { instalado: false },
  proyecto_activo: '', flujo: { activo: false, sesion: null, historial: [] },
  cowork: { activo: false, sesion_activa: '' }, experto: { etiqueta: 'Local', modo: 'local', areas: [], catalogo: [] },
});
const response = (data, status = 200) => ({ ok: status < 400, status, json: async () => data });
w.fetch = async (url, opts = {}) => {
  const body = JSON.parse(opts.body || '{}');
  if (url === '/api/estado') return response(estadoServidor());
  if (url === '/api/autocuidado') return response(autocuidado);
  if (url === '/api/capacidades') return response({ perfil: 'desarrollo', sandbox });
  if (url === '/api/mcp') return response({ servidores: [], avisos: [], herramientas: 0 });
  if (url === '/api/tareas') return response([]);
  if (url === '/api/proyectos') return response([]);
  if (url.startsWith('/api/conversaciones') && !opts.body) return response({ activa: null, ids: [], conversaciones: [], retencion: 30 });
  if (url.startsWith('/api/historial')) return response([]);
  if (url === '/api/config') return response({ ok: true });
  if (url === '/api/bitacora') return response({ verificacion: { valida: true, eventos: 0 }, eventos: [] });
  if (url === '/api/confianza') return response(confianza);
  return response({ ok: true });
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = (n = 3) => new Promise((resolve) => setTimeout(resolve, n * 25));

(async () => {
  await tick(8);

  // Zona de confianza visible con datos reales del stub.
  assert.equal($('zonaVerdad').hidden, false, 'la zona de confianza aparece con la prueba disponible');
  assert.equal($('zonaVerdadTitulo').textContent, 'Bitácora íntegra');
  assert($('zonaVerdadDetalle').textContent.includes('3 evento(s) verificado(s)'));
  assert($('zonaVerdadDetalle').textContent.includes('2 día(s) en el diario'));
  assert.equal($('zonaVerdad').classList.contains('rota'), false);
  assert($('zonaZonas').contains($('zonaVerdad')), 'la confianza vive en el contenedor de zonas');

  // Tarjeta del diario en el tablero.
  assert.equal($('inicioDiasEscritos').textContent, '2');
  assert($('inicioDiarioDetalle').textContent.includes('Último día escrito'));

  // El diálogo: cadena íntegra, rechazos, jaula y diario navegable.
  $('zonaVerdad').click();
  assert($('dlgConfianza').hasAttribute('open'), 'la zona abre el diálogo de la prueba');
  assert($('confianzaVerificacion').textContent.includes('Cadena íntegra: 3 evento(s)'));
  assert($('confianzaHash').textContent.includes('Huella más reciente: abc123def456'));
  assert($('confianzaResumen').textContent.includes('Permisos rechazados'));
  assert($('confianzaResumen').textContent.includes('Landlock verificado con sonda activa'));
  assert.equal($('selDiarioDia').children.length, 2, 'los dos días escritos aparecen en el selector');
  assert($('diarioContenido').textContent.includes('# Kori · 2026-12-26'));
  $('selDiarioDia').value = '1';
  $('selDiarioDia').dispatchEvent(new w.Event('change', { bubbles: true }));
  assert($('diarioContenido').textContent.includes('# Kori · 2026-12-25'), 'cambiar de día cambia el contenido');
  $('btnCerrarConfianza').click();
  assert.equal($('dlgConfianza').hasAttribute('open'), false);

  // La tarjeta del diario también abre la prueba.
  $('btnInicioDiario').click();
  assert($('dlgConfianza').hasAttribute('open'), 'la tarjeta del diario abre el mismo diálogo');
  $('btnCerrarConfianza').click();

  // Cadena rota: la zona pasa a rojo y el diálogo lo dice sin rodeos.
  confianza = {
    ...confianza,
    verificacion: { valida: false, eventos: 1, ultimo_hash: '', error: 'línea 2: huella no coincide' },
    resumen: { total: 3, archivos: ['bitacora.jsonl'], danados: ['bitacora.jsonl'], por_accion: {}, rechazos: 0, errores: 0, auto_aprobadas: 0 },
  };
  $('btnComprobarCadena').click();
  await tick(8);
  assert.equal($('zonaVerdadTitulo').textContent, 'Cadena rota');
  assert.equal($('zonaVerdad').classList.contains('rota'), true, 'la zona marca la rotura');
  assert($('zonaVerdadDetalle').textContent.includes('Evento 1'));
  $('zonaVerdad').click();
  assert($('confianzaVerificacion').textContent.includes('Cadena rota tras 1 evento(s)'));
  assert($('confianzaVerificacion').textContent.includes('línea 2: huella no coincide'));
  assert($('confianzaResumen').textContent.includes('fichero(s) dañado(s)'));
  $('btnCerrarConfianza').click();

  // Endpoint degradado o caído: la zona se oculta, la confianza no se finge.
  confianza = { ok: true };
  $('btnComprobarCadena').click();
  await tick(8);
  assert.equal($('zonaVerdad').hidden, true, 'sin prueba válida la zona se oculta');
  $('zonaVerdad').click();
  assert($('confianzaVerificacion').textContent.includes('no está disponible'));
  $('btnCerrarConfianza').click();

  // Sin días escritos aún: mensaje honesto, no un vacío.
  confianza = {
    ...confianza, verificacion: { valida: true, eventos: 0, ultimo_hash: '', error: '' },
    resumen: { total: 0, archivos: [], danados: [], por_accion: {}, rechazos: 0, errores: 0, auto_aprobadas: 0 },
    diario: { dias: [], total: 0 },
  };
  $('btnComprobarCadena').click();
  await tick(8);
  assert.equal($('inicioDiasEscritos').textContent, '0');
  assert($('inicioDiarioDetalle').textContent.includes('Se escribe al apagar'));
  $('zonaVerdad').click();
  assert($('diarioContenido').textContent.includes('cierra y firma su día al apagar'));
  $('btnCerrarConfianza').click();

  console.log('OK: zona de confianza íntegra/rota/ausente, diario navegable, tarjeta del tablero y diálogo honesto.');
  w.close();
})().catch((error) => { console.error(error); w.close(); process.exitCode = 1; });
