/* Pruebas DOM para historial local, diagnóstico, privacidad previa y recuperación de borradores. */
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
w.prompt = (_mensaje, anterior) => `${anterior} editada`;
let diagnosticoCopiado = '';
Object.defineProperty(w.navigator, 'clipboard', { configurable: true, value: {
  writeText: async (texto) => { diagnosticoCopiado = texto; },
} });

const idActual = 'a'.repeat(32), idAnterior = 'b'.repeat(32);
let activo = idActual;
let mensajes = [
  { role: 'user', content: 'Preparar un informe local', ctx: '[lunes 2026-11-17 12:00]' },
  { role: 'assistant', content: 'Primero revisemos las fuentes.', cerebro: 'local', transparencia: {
    servicio: 'Ollama local', modelo: 'qwen3:4b-instruct', datos: ['Procesamiento local.'], herramientas: [], fuentes: [],
  } },
];
let items = [
  { id: idActual, titulo: 'Preparar un informe local', creada: '2026-11-17T12:00:00Z', actualizada: '2026-11-17T12:01:00Z', cantidad: 2, activa: true },
  { id: idAnterior, titulo: 'Notas de redes', creada: '2026-11-16T12:00:00Z', actualizada: '2026-11-16T12:01:00Z', cantidad: 2, activa: false },
];
let modo = 'local';
let falloChat = true;
let estadoEquipoControl = 'normal', terminarEquipo, llamadasEquipo = 0;
let generacion = [];
let resultadoProveedor = { ok: false, conectado: true, modelo_disponible: null, advertencia: true, modelos: [], detalle: 'Router gratuito; disponibilidad no comprobada.' };
const archivos = [{ id: 'f1', nombre: 'pauta.pdf', paginas: 3, caracteres: 430 }];
w.sessionStorage.setItem(`kori-borrador-v1:${idActual}`, JSON.stringify({ texto: 'Borrador que debe volver', archivos: ['f1'] }));
w.sessionStorage.setItem(`kori-borrador-v1:${idAnterior}`, JSON.stringify({ texto: 'Borrador del chat anterior', archivos: [] }));
const estadoServidor = () => ({
  sin_internet: false, modo_tutor: false, cerebro: modo, usuario: 'Kryo', datos: '/ruta/privada/no-copiar',
  permisos: 'desarrollo', elegir_modelo: false, preguntar_modelo: false, buscar_web: false,
  local: { ok: true, modelo: 'qwen3:4b-instruct', modelo_presente: true, modelos: ['qwen3:4b-instruct'] },
  nube: { configurada: true, modelo: 'claude-haiku-5-5', modelos: ['claude-haiku-5-5'] },
  claude_code: { instalado: true }, proyecto_activo: '', flujo: { activo: false, sesion: null, historial: [] },
  cowork: { activo: false, sesion_activa: '' },
  salud_ia: { modelo: 'modelo-prueba', latencia_primera_salida_s: 1.25, duracion_s: 3.5 },
  experto: { etiqueta: 'Combinado', modo: 'combinado', areas: [], catalogo: [] },
});
const respuesta = (data, status = 200) => ({ ok: status < 400, status, json: async () => data });
w.fetch = async (url, opts = {}) => {
  const body = JSON.parse(opts.body || '{}');
  if (url === '/api/estado') return respuesta(estadoServidor());
  if (url === '/api/proveedores/probar') return respuesta(resultadoProveedor);
  if (url === '/api/proveedores/probar-generacion') { generacion.push(body); return respuesta({ ok: true, detalle: 'Respuesta en streaming recibida.' }); }
  if (url === '/api/sistema/resumen') {
    llamadasEquipo++;
    if (estadoEquipoControl === 'esperar') return new Promise((resolve) => { terminarEquipo = resolve; });
    if (estadoEquipoControl === 'fallar') throw new Error('equipo no disponible');
    return respuesta({ datos: { sistema: { nombre: 'Windows', version: '11' },
      procesadores_logicos: 8, memoria: { disponible_bytes: 2147483648, total_bytes: 4294967296, porcentaje_usado: 50 },
      disco_usuario: { libre_bytes: 10737418240, total_bytes: 21474836480, porcentaje_usado: 50 } },
      avisos: [], limites: 'No revisa archivos ni procesos.' });
  }
  if (url === '/api/proyectos') return respuesta([]);
  if (url === '/api/tareas') return respuesta([]);
  if (url === '/api/archivos') return respuesta({ archivos, total: archivos.length });
  if (url.startsWith('/api/historial')) return respuesta(mensajes);
  if (url === '/api/config') { if (body.cerebro) modo = body.cerebro; return respuesta({ ok: true }); }
  if (url.startsWith('/api/conversaciones') && !opts.body) return respuesta({ activa: activo, conversaciones: items, ids: items.map((c) => c.id), retencion: 30 });
  if (url === '/api/conversaciones' && body.accion === 'abrir') {
    activo = body.id; items = items.map((c) => ({ ...c, activa: c.id === activo }));
    mensajes = activo === idAnterior
      ? [{ role: 'user', content: 'Notas de redes', ctx: '' }, { role: 'assistant', content: 'OSPF y VLAN.', cerebro: 'local' }]
      : [{ role: 'user', content: 'Preparar un informe local', ctx: '' }, { role: 'assistant', content: 'Primero revisemos las fuentes.', cerebro: 'local' }];
    return respuesta({ activa: activo, conversaciones: items, retencion: 30 });
  }
  if (url === '/api/conversaciones' && body.accion === 'renombrar') {
    items = items.map((c) => c.id === body.id ? { ...c, titulo: body.titulo, activa: c.id === activo } : { ...c, activa: c.id === activo });
    return respuesta({ activa: activo, conversaciones: items, retencion: 30 });
  }
  if (url === '/api/conversaciones' && body.accion === 'eliminar') {
    items = items.filter((c) => c.id !== body.id);
    return respuesta({ activa: activo, conversaciones: items, retencion: 30 });
  }
  if (url === '/api/conversaciones' && body.accion === 'nueva') {
    activo = 'c'.repeat(32);
    items = items.map((c) => ({ ...c, activa: false }));
    mensajes = [];
    return respuesta({ activa: activo, conversaciones: items, retencion: 30 });
  }
  if (url === '/api/bitacora') return respuesta({ verificacion: { valida: true, eventos: 0 }, eventos: [] });
  if (url === '/api/bitacora/resumen') return respuesta({ total: 12, archivos: 1, danados: 0,
    por_accion: { leer_archivo: 5, ejecutar_comando: 4 }, rechazos: 1, errores: 0, auto_aprobadas: 2,
    primera: '2026-12-27T10:00:00', ultima: '2026-12-27T12:30:00' });
  if (url === '/api/chat') {
    if (falloChat) throw new TypeError('conexión de prueba interrumpida');
    return respuesta({});
  }
  return respuesta({ ok: true });
};
w.eval(fs.readFileSync(path.join(root, 'static/voz.js'), 'utf8'));
w.eval(fs.readFileSync(path.join(root, 'static/app.js'), 'utf8'));
const tick = (n = 2) => new Promise((resolve) => setTimeout(resolve, n * 25));

(async () => {
  await tick(4);
  assert.equal(estadoServidor().cerebro, 'local');
  $('ajPresetCompatible').value = 'openrouter';
  $('ajPresetCompatible').dispatchEvent(new w.Event('change'));
  assert.equal($('ajObtenerClave').href, 'https://openrouter.ai/settings/keys');
  assert.equal($('ajObtenerClave').hidden, false);
  resultadoProveedor = { ok: false, conectado: true, advertencia: true,
    detalle: 'Falta una API key', modelos: ['openrouter/free', 'proveedor/modelo:free', 'proveedor/pago'] };
  $('btnProbarCompatible').click(); await tick();
  assert.equal($('ajListaModelos').options.length, 4);
  assert($('ajPruebaCompatible').textContent.includes('Falta una API key'));
  $('ajListaModelos').value = 'proveedor/modelo:free';
  $('ajListaModelos').dispatchEvent(new w.Event('change'));
  assert.equal($('ajCompatibleModelo').value, 'proveedor/modelo:free');
  $('btnProbarGeneracion').click(); await tick();
  assert($('dlgAviso').open);
  assert($('avisoTexto').textContent.includes('generar cargos'));
  $('avisoNo').click(); await tick();
  assert.equal(generacion.length, 0);
  $('btnProbarGeneracion').click(); await tick(); $('avisoSi').click(); await tick();
  assert.equal(generacion.length, 1);
  assert.equal(generacion[0].confirmar, true);
  assert.equal(generacion[0].compatible_modelo, 'proveedor/modelo:free');
  assert.equal($('ajPruebaCompatible').className, 'aj-carga ok');
  $('ajCompatibleUrl').value = 'https://otro.example/v1';
  $('ajCompatibleUrl').dispatchEvent(new w.Event('input'));
  assert.equal($('ajListaModelos').disabled, true);
  assert.equal($('ajObtenerClave').hidden, true);
  resultadoProveedor = { ok: false, conectado: true, modelo_disponible: null, advertencia: true, modelos: [], detalle: 'Router gratuito; disponibilidad no comprobada.' };
  $('ajCompatibleUrl').value = 'https://openrouter.ai/api/v1';
  $('ajCompatibleModelo').value = 'openrouter/free';
  $('btnProbarCompatible').click(); await tick();
  assert.equal($('ajPruebaCompatible').className, 'aj-carga aviso');
  assert($('ajPruebaCompatible').textContent.includes('disponibilidad no comprobada'));
  resultadoProveedor = { ok: false, conectado: false, modelo_disponible: null, detalle: 'Error HTTP 401' };
  $('btnProbarCompatible').click(); await tick();
  assert.equal($('ajPruebaCompatible').className, 'aj-carga mal');
  assert($('ajPruebaCompatible').textContent.includes('HTTP 401'));
  assert.equal($('entrada').value, 'Borrador que debe volver');
  assert($('adjuntosPendientes').textContent.includes('pauta.pdf'));
  assert($('privacidadTexto').textContent.includes('no se envía a Anthropic'));
  assert(w.sessionStorage.getItem(`kori-borrador-v1:${idActual}`).includes('Borrador que debe volver'));

  $('estado').click();
  assert($('dlgDiagnostico').hasAttribute('open'));
  assert($('listaDiagnostico').textContent.includes('Ollama local'));
  assert($('listaDiagnostico').textContent.includes('Anthropic API'));
  assert($('listaDiagnostico').textContent.includes('primera salida 1.3 s'));
  assert($('listaDiagnostico').textContent.includes('puede corresponder a un turno anterior') || $('listaDiagnostico').textContent.includes('Puede corresponder a un turno anterior'));
  $('btnEstadoEquipo').click(); await tick();
  assert($('equipoResultados').textContent.includes('Windows 11'));
  assert($('equipoResultados').textContent.includes('2.0 GiB disponibles de 4.0 GiB'));
  assert($('equipoEstado').textContent.includes('No revisa archivos'));
  assert.equal($('btnEstadoEquipo').disabled, false);
  $('btnBitacoraResumen').click(); await tick();
  const resumenTxt = $('bitacoraResumen').textContent;
  assert(resumenTxt.includes('12 en 1 archivo'), resumenTxt);
  assert(resumenTxt.includes('2026-12-27T10:00:00'));
  assert(resumenTxt.includes('leer_archivo ×5'));
  assert(resumenTxt.includes('2 comando(s) aprobado(s) sin ficha'));
  assert(resumenTxt.includes('1 herramienta(s) que Kryo decidió no ejecutar'));
  assert(resumenTxt.includes('Sin registros dañados'));
  assert.equal($('btnBitacoraResumen').disabled, false);
  $('btnCopiarDiagnostico').click(); await tick();
  assert(diagnosticoCopiado.includes('"clave_configurada": true'));
  assert(!diagnosticoCopiado.includes('/ruta/privada'));
  assert(!diagnosticoCopiado.includes('Preparar un informe local'));
  estadoEquipoControl = 'esperar';
  $('equipoEnVivo').checked = true;
  $('equipoEnVivo').dispatchEvent(new w.Event('change'));
  await tick();
  assert.equal(llamadasEquipo, 2);
  $('btnEstadoEquipo').click(); await tick();
  assert.equal(llamadasEquipo, 2, 'no debe iniciar solicitudes simultáneas');
  $('btnCerrarDiagnostico').click();
  $('dlgDiagnostico').dispatchEvent(new w.Event('close'));
  assert.equal($('equipoEnVivo').checked, false);
  terminarEquipo(respuesta({ datos: { sistema: { nombre: 'Dato antiguo', version: '' } }, avisos: [] }));
  await tick();
  assert(!$('equipoResultados').textContent.includes('Dato antiguo'));
  assert.equal($('btnEstadoEquipo').disabled, false);
  $('estado').click();
  estadoEquipoControl = 'fallar';
  $('equipoEnVivo').checked = true;
  $('equipoEnVivo').dispatchEvent(new w.Event('change'));
  await tick();
  assert.equal($('equipoEnVivo').checked, false);
  assert($('equipoEstado').textContent.includes('No se pudo consultar'));
  $('btnCerrarDiagnostico').click();
  $('dlgDiagnostico').dispatchEvent(new w.Event('close'));

  $('cerNube').click();
  await tick();
  assert($('privacidadTexto').textContent.includes('Anthropic API'));
  $('btnVerDatos').click();
  assert($('dlgTransparencia').hasAttribute('open'));
  assert($('trModelo').textContent.includes('Anthropic API'));
  $('btnCerrarTransparencia').click();

  $('btnHistorial').click();
  await tick(3);
  assert($('dlgConversaciones').hasAttribute('open'));
  $('buscarConversaciones').value = 'notas'; $('buscarConversaciones').dispatchEvent(new w.Event('input', { bubbles: true }));
  assert.equal($('listaConversaciones').querySelectorAll('.conversacion-registro').length, 1);
  $('buscarConversaciones').value = ''; $('buscarConversaciones').dispatchEvent(new w.Event('input', { bubbles: true }));
  const inactivaInicial = $('listaConversaciones').querySelector('.conversacion-registro:not(.activa)');
  inactivaInicial.querySelector('.btn:not(.peligro)').click();
  await tick(3);
  assert($('listaConversaciones').textContent.includes('Notas de redes editada'));
  $('listaConversaciones').querySelector('.conversacion-registro:not(.activa) .conversacion-abrir').click();
  await tick(4);
  assert.equal($('entrada').value, 'Borrador del chat anterior');
  assert($('mensajes').textContent.includes('OSPF y VLAN.'));
  assert.equal(w.sessionStorage.getItem(`kori-borrador-v1:${idActual}`).includes('Borrador que debe volver'), true);
  const anterior = [...$('listaConversaciones').querySelectorAll('.conversacion-registro')]
    .find((fila) => fila.textContent.includes('Preparar un informe local'));
  anterior.querySelector('.peligro').click();
  await tick(3);
  assert(!$('listaConversaciones').textContent.includes('Preparar un informe local'));
  assert.equal($('btnHistorial').textContent, 'Historial (1)');
  assert.equal(w.sessionStorage.getItem(`kori-borrador-v1:${idActual}`), null);

  $('btnCerrarHistorial').click();
  $('entrada').value = 'Mensaje interrumpido';
  $('entrada').dispatchEvent(new w.Event('input', { bubbles: true }));
  $('formChat').dispatchEvent(new w.Event('submit', { bubbles: true, cancelable: true }));
  $('entrada').value = 'Borrador nuevo';
  $('entrada').dispatchEvent(new w.Event('input', { bubbles: true }));
  await tick(5);
  assert.equal($('entrada').value, 'Borrador nuevo');
  assert($('notaPie').textContent.includes('borrador actual sigue intacto'));
  const recuperar = [...$('mensajes').querySelectorAll('button')]
    .find((b) => b.textContent === 'Recuperar el mensaje enviado');
  assert(recuperar);
  recuperar.click();
  assert.equal($('entrada').value, 'Mensaje interrumpido');
  assert(w.sessionStorage.getItem(`kori-borrador-v1:${idAnterior}`).includes('Mensaje interrumpido'));

  $('btnNueva').click(); await tick(5);
  assert.equal(activo, 'c'.repeat(32));
  assert($('bienvenida').hidden === false);
  assert(!items.some((c) => c.id === idActual));
  assert(items.some((c) => c.id === idAnterior));
  console.log('OK: historial local, diagnóstico seguro, privacidad, borradores y recuperación tras cortes.');
  w.close();
})().catch((e) => { console.error(e); w.close(); process.exitCode = 1; });
