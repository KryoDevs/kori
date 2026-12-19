/* Cowork UI: renderizado y efectos del flujo secuencial, aislados del chat principal. */
(() => {
  window.KoriCoworkUI = ({ api, $, el, TOKEN, recargarUnaVez }) => {
  const coUI = { data: null, activeId: '', lastRunId: '', selectedId: '', enCurso: false, iniciando: false,
    sondeo: null, vistas: new Map(), detalleCarga: 0, reanudarCargando: false };
  const coEtiquetaProveedor = (p) => p === 'anthropic' ? 'Anthropic API' : 'Ollama local';
  const coNombreEstado = (s) => ({
    preparando: 'Preparando', ejecutando: 'En curso', pendiente: 'Pendiente', completado: 'Completado',
    cancelado: 'Detenido', interrumpido: 'Interrumpido', error: 'Error',
  }[s] || s || 'Sin estado');
  const coHashCorto = (h) => h ? `${String(h).slice(0, 18)}…` : 'sin hash';

  function coIdNuevo() {
    return `agente-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`.slice(0, 32);
  }

  function coModelOptions(proveedor, seleccionado) {
    const d = coUI.data || {};
    const local = proveedor === 'local';
    const global = local ? d.modelo_local_global : d.modelo_nube_global;
    const disponibles = local ? (d.modelos_locales || []) : (d.modelos_nube || []);
    const opciones = [el('option', { value: '', text: `Modelo global · ${global || 'sin configurar'}` })];
    const nombres = [...new Set(disponibles.map(String))];
    if (seleccionado && !nombres.includes(seleccionado)) nombres.push(seleccionado);
    for (const nombre of nombres) {
      const etiqueta = local && !(d.modelos_locales || []).includes(nombre)
        ? `${nombre} · no aparece en Ollama` : nombre;
      opciones.push(el('option', { value: nombre, text: etiqueta }));
    }
    return opciones;
  }

  function coLeerEquipo() {
    return [...$('coEquipo').querySelectorAll('.co-agente')].map((tarjeta) => ({
      id: tarjeta.dataset.id,
      nombre: tarjeta.querySelector('.co-nombre').value.trim(),
      rol: tarjeta.querySelector('.co-rol').value,
      proveedor: tarjeta.querySelector('.co-proveedor').value,
      modelo: tarjeta.querySelector('.co-modelo').value,
      enfoque: tarjeta.querySelector('.co-enfoque').value.trim(),
    }));
  }

  function coActualizarNube() {
    const equipo = $('coEquipo');
    const usaNube = [...equipo.querySelectorAll('.co-proveedor')].some((s) => s.value === 'anthropic');
    $('coNubeCaja').hidden = !usaNube;
    if (!usaNube) $('coConfirmarNube').checked = false;
    if (usaNube && coUI.data && !coUI.data.nube_configurada) {
      $('coEstado').textContent = 'Hay agentes Anthropic, pero falta configurar la API key en Ajustes.';
    }
  }

  function coInvalidarConsentimientoNube() {
    $('coConfirmarNube').checked = false;
  }
  const plantillas = {
    plan: 'Objetivo: [qué quiero lograr]\nContexto: [datos disponibles]\nRestricciones: [tiempo, recursos o requisitos]\nEntrega esperada: un plan por pasos con riesgos y verificaciones.',
    revision: 'Propuesta a revisar: [pega aquí el texto]\nContexto: [para quién y para qué]\nCriterios: busca errores, supuestos débiles y aspectos que requieren evidencia.',
    decision: 'Decisión: [qué debo elegir]\nAlternativas: [opciones]\nCriterios: [coste, tiempo, riesgos]\nEntrega: compara opciones, indica incertidumbres y sugiere próximos pasos.',
  };
  $('btnCoPlantilla').addEventListener('click', () => {
    const plantilla = plantillas[$('coPlantilla').value];
    if (!plantilla) return;
    if ($('coObjetivo').value.trim() && !window.confirm('La plantilla reemplazará el objetivo escrito. ¿Continuar?')) return;
    $('coObjetivo').value = plantilla;
    coInvalidarConsentimientoNube();
    $('coObjetivo').focus();
  });
  $('coObjetivo').addEventListener('input', coInvalidarConsentimientoNube);
  $('coEquipo').addEventListener('input', coInvalidarConsentimientoNube);
  $('coEquipo').addEventListener('change', coInvalidarConsentimientoNube);

  function coPintarEquipo(agentes = []) {
    const caja = $('coEquipo');
    coInvalidarConsentimientoNube();
    caja.replaceChildren();
    for (const [i, agente] of agentes.entries()) {
      const n = i + 1;
      const tarjeta = el('article', { class: 'co-agente', 'data-id': agente.id });
      const nombre = el('input', { class: 'co-nombre', id: `coNombre${n}`, type: 'text', maxlength: '40', value: agente.nombre || '' });
      const rol = el('select', { class: 'co-rol', id: `coRol${n}` },
        ...(coUI.data?.roles || []).map((r) => el('option', { value: r.id, text: r.nombre })));
      rol.value = agente.rol || 'especialista';
      const descRol = el('p', { class: 'ayuda co-rol-desc' });
      const pintarDesc = () => { descRol.textContent = coUI.data?.roles?.find((r) => r.id === rol.value)?.descripcion || ''; };
      pintarDesc();
      rol.addEventListener('change', () => { pintarDesc(); coActualizarControles(); });

      const proveedor = el('select', { class: 'co-proveedor', id: `coProveedor${n}` },
        el('option', { value: 'local', text: 'Ollama local' }),
        el('option', { value: 'anthropic', text: 'Anthropic API' }));
      proveedor.value = agente.proveedor || 'local';
      const modelo = el('select', { class: 'co-modelo', id: `coModelo${n}` },
        ...coModelOptions(proveedor.value, agente.modelo || ''));
      modelo.value = agente.modelo || '';
      proveedor.addEventListener('change', () => {
        const previo = modelo.value;
        modelo.replaceChildren(...coModelOptions(proveedor.value, ''));
        modelo.value = proveedor.value === agente.proveedor ? previo : '';
        coActualizarNube();
      });
      const enfoque = el('textarea', { class: 'co-enfoque', id: `coEnfoque${n}`, rows: '2', maxlength: '600',
        placeholder: 'Enfoque adicional (opcional, máximo 600 caracteres)' });
      enfoque.value = agente.enfoque || '';
      const quitar = el('button', { class: 'btn fantasma peligro co-quitar', type: 'button', text: 'Quitar agente',
        title: 'El equipo debe conservar al menos dos agentes' });
      quitar.disabled = agentes.length <= 2;
      quitar.addEventListener('click', () => {
        if (coUI.activeId || coUI.iniciando || coUI.enCurso) return;
        const equipo = coLeerEquipo();
        if (equipo.length <= 2) return;
        equipo.splice(i, 1);
        coPintarEquipo(equipo);
      });
      tarjeta.append(
        el('header', { class: 'co-agente-cabeza' }, el('strong', { text: `Agente ${n}` }), quitar),
        el('label', { for: nombre.id, text: 'Nombre visible' }), nombre,
        el('label', { for: rol.id, text: 'Rol de trabajo' }), rol, descRol,
        el('label', { for: proveedor.id, text: 'Proveedor IA' }), proveedor,
        el('label', { for: modelo.id, text: 'Modelo (vacío = modelo global configurado)' }), modelo,
        el('label', { for: enfoque.id, text: 'Enfoque adicional' }), enfoque,
      );
      caja.append(tarjeta);
    }
    $('btnCoworkAgregar').disabled = agentes.length >= 4 || !!coUI.activeId;
    $('btnCoworkGuardar').disabled = !!coUI.activeId;
    coActualizarNube();
    coActualizarControles();
  }

  function coPintarHistorial(sesiones = []) {
    const lista = $('coHistorial');
    lista.replaceChildren();
    if (!sesiones.length) {
      lista.append(el('li', { class: 'ayuda', text: 'Todavía no hay sesiones guardadas.' }));
      return;
    }
    for (const s of sesiones) {
      const fecha = s.creado ? new Date(s.creado).toLocaleString('es-CL') : 'Fecha no disponible';
      const boton = el('button', { class: `co-sesion${s.id === coUI.selectedId ? ' activa' : ''}`, type: 'button' },
        el('strong', { text: `${coNombreEstado(s.estado)} · ${fecha}` }),
        el('span', { text: String(s.objetivo || '').slice(0, 220) }));
      boton.addEventListener('click', () => coCargarDetalle(s.id));
      const fila = el('li', { class: 'co-sesion-fila' }, boton);
      if (s.estado === 'interrumpido') {
        fila.append(el('button', { class: 'btn linea co-reanudar', type: 'button', text: 'Reanudar sesión',
          disabled: coUI.activeId || coUI.iniciando || coUI.enCurso || coUI.reanudarCargando,
          onclick: () => coReanudarSesion(s) }));
      }
      lista.append(fila);
    }
  }

  function coTarjetaPaso(paso, indice) {
    const articulo = el('article', { class: `co-paso co-${paso.estado || 'pendiente'}`, 'data-step-id': paso.id });
    const estadoPaso = el('span', { class: 'co-paso-estado', text: coNombreEstado(paso.estado) });
    const modeloTxt = `${coEtiquetaProveedor(paso.proveedor)} · ${paso.modelo || 'modelo no informado'}`;
    const tiempo = paso.duracion_s == null ? '' : ` · ${Number(paso.duracion_s).toFixed(1)} s`;
    const meta = el('p', { class: 'ayuda co-paso-meta', text: `${modeloTxt}${tiempo}` });
    const metricas = paso.metricas || {};
    const tokens = metricas.entrada_tokens || metricas.salida_tokens
      ? ` · ${metricas.entrada_tokens || 0} tokens de entrada / ${metricas.salida_tokens || 0} de salida` : '';
    meta.textContent += tokens;
    const sistema = el('pre', { class: 'co-pre', text: paso.sistema || 'Aún no se preparan las instrucciones.' });
    const entrada = el('pre', { class: 'co-pre', text: paso.entrada || 'Aún no se prepara el contexto.' });
    const salida = el('pre', { class: 'co-salida co-pre', text: paso.salida || (paso.estado === 'ejecutando' ? 'Generando…' : 'Sin salida.') });
    const contexto = el('details', { class: 'co-contexto' },
      el('summary', { text: `Contexto exacto enviado · ${paso.entrada_caracteres || 0} caracteres · ${coHashCorto(paso.entrada_sha256)}` }),
      el('strong', { text: 'Instrucción de sistema' }), sistema,
      el('strong', { text: 'Entrada del agente' }), entrada);
    const resultado = el('details', { class: 'co-resultado' }, el('summary', { text: `Salida del agente · ${paso.salida_caracteres || 0} caracteres · ${coHashCorto(paso.salida_sha256)}` }), salida);
    if (paso.estado === 'ejecutando') resultado.open = true;
    const resumenSalida = resultado.querySelector('summary');
    const error = paso.error ? el('p', { class: 'error', text: paso.error }) : null;
    const anteriores = Array.isArray(paso.intentos_previos) ? paso.intentos_previos : [];
    const historialIntentos = anteriores.length ? el('details', { class: 'co-contexto' },
      el('summary', { text: `Intentos anteriores conservados (${anteriores.length})` }),
      ...anteriores.map((intento, i) => el('div', {},
        el('strong', { text: `Intento ${i + 1} · ${coNombreEstado(intento.estado)}` }),
        intento.error ? el('p', { class: 'error', text: intento.error }) : null,
        intento.salida ? el('pre', { class: 'co-pre', text: intento.salida })
          : el('p', { class: 'ayuda', text: 'No se guardó una respuesta completa; el resultado anterior quedó ambiguo.' })))) : null;
    if (Number(paso.intentos) > 1) meta.textContent += ` · intento actual ${paso.intentos}`;
    articulo.append(el('header', { class: 'co-paso-cabeza' },
        el('strong', { text: `${indice + 1}. ${paso.nombre || 'Agente'} · ${paso.rol_nombre || paso.rol || ''}` }), estadoPaso),
      meta, contexto, resultado, error, historialIntentos);
    return { articulo, estadoPaso, meta, salida, resumenSalida, intentos: Number(paso.intentos) || 0,
      intentosPrevios: anteriores, contexto, resultado, sistema, entrada };
  }

  function coPintarFlujo(sesion) {
    coUI.vistas.clear();
    $('coPasos').replaceChildren();
    if (!sesion) return;
    $('coEstado').textContent = `${coNombreEstado(sesion.estado)} · ${sesion.pasos?.length || 0} agentes · ${sesion.objetivo || ''}`;
    for (const [i, paso] of (sesion.pasos || []).entries()) {
      const vista = coTarjetaPaso(paso, i);
      $('coPasos').append(vista.articulo);
      coUI.vistas.set(paso.id, vista);
    }
  }

  function coPintarRegistro(sesion) {
    coUI.selectedId = sesion.id;
    $('btnCoworkEliminar').hidden = sesion.id === coUI.activeId;
    $('btnCoworkEliminar').dataset.confirmar = '';
    $('btnCoworkEliminar').textContent = 'Eliminar registro seleccionado';
    const pasos = (sesion.pasos || []).map((p, i) => coTarjetaPaso(p, i));
    const resumenHash = sesion.resultado_sha256
      ? el('p', { class: 'ayuda', text: `Hash del resultado final: ${sesion.resultado_sha256}` }) : null;
    $('coRegistroDetalle').replaceChildren(
      el('div', { class: 'co-resumen' },
        el('strong', { text: `${coNombreEstado(sesion.estado)} · ${sesion.creado || ''}` }),
        el('p', { text: sesion.objetivo || '' }),
        sesion.error ? el('p', { class: 'error', text: sesion.error }) : null,
        resumenHash),
      ...pasos.map((p) => p.articulo));
    coPintarHistorial(coUI.data?.sesiones || []);
  }

  async function coCargarDetalle(id) {
    const solicitud = ++coUI.detalleCarga;
    try {
      const sesion = await api(`/api/cowork?id=${encodeURIComponent(id)}`);
      if (solicitud !== coUI.detalleCarga) return;
      coPintarRegistro(sesion);
    } catch (e) {
      if (solicitud === coUI.detalleCarga) $('coError').textContent = e.message;
    }
  }

  function coActualizarControles() {
    const activo = !!coUI.activeId;
    const bloqueado = activo || coUI.enCurso || coUI.iniciando || coUI.reanudarCargando;
    const equipo = $('coEquipo');
    const cantidad = equipo.querySelectorAll('.co-agente').length;
    $('btnCoworkIniciar').disabled = bloqueado || !coUI.data;
    $('btnCoworkDetener').hidden = !activo && !coUI.iniciando;
    $('btnCoworkEliminar').disabled = bloqueado;
    for (const boton of $('coHistorial').querySelectorAll('.co-reanudar')) boton.disabled = bloqueado;
    $('coObjetivo').disabled = bloqueado;
    $('coPlantilla').disabled = bloqueado;
    $('btnCoPlantilla').disabled = bloqueado;
    $('coConfirmarNube').disabled = bloqueado;
    $('btnCoworkAgregar').disabled = bloqueado || cantidad >= 4;
    $('btnCoworkGuardar').disabled = bloqueado;
    $('btnCoworkSintesis').disabled = bloqueado || cantidad >= 4 || !!equipo.querySelector('.co-rol option:checked[value="sintesis"]');
    for (const campo of equipo.querySelectorAll('input,select,textarea')) campo.disabled = bloqueado;
    for (const boton of equipo.querySelectorAll('button')) {
      boton.disabled = bloqueado || (boton.classList.contains('co-quitar') && cantidad <= 2);
    }
  }

  async function coCargarEstado() {
    const datos = await api('/api/cowork');
    coUI.data = datos;
    $('coRutaRegistro').textContent = datos.registro || 'data/cowork.json';
    if (!coUI.enCurso) {
      coPintarEquipo(datos.agentes || []);
      coPintarHistorial(datos.sesiones || []);
    }
    const activoAnterior = coUI.activeId;
    coUI.activeId = datos.sesion_activa || '';
    coUI.iniciando = !!datos.iniciando && !coUI.activeId;
    if (coUI.activeId) coUI.lastRunId = coUI.activeId;
    if (coUI.activeId) {
      if (coUI.activeId !== activoAnterior || !coUI.enCurso) {
        const sesion = await api(`/api/cowork?id=${encodeURIComponent(coUI.activeId)}`);
        if (!coUI.enCurso) coPintarFlujo(sesion);
      }
      if (!coUI.enCurso) $('coEstado').textContent = 'Hay un flujo Cowork en ejecución. Puedes revisar el progreso o solicitar su detención.';
    } else if (coUI.iniciando && !coUI.enCurso) {
      $('coEstado').textContent = 'Validando el equipo antes de iniciar; todavía no se han enviado instrucciones a los modelos.';
    }
    coActualizarControles();
  }

  function coIniciarSondeo() {
    clearInterval(coUI.sondeo);
    coUI.sondeo = setInterval(async () => {
      if (coUI.enCurso || (!coUI.activeId && !coUI.iniciando)) return;
      try {
        const d = await api('/api/cowork');
        coUI.data = d;
        const activo = d.sesion_activa || '';
        coUI.iniciando = !!d.iniciando && !activo;
        if (activo) {
          const sesion = await api(`/api/cowork?id=${encodeURIComponent(activo)}`);
          coUI.activeId = activo; coUI.lastRunId = activo;
          coPintarFlujo(sesion);
        } else if (coUI.iniciando) {
          coUI.activeId = '';
          $('coEstado').textContent = 'Validando el equipo antes de iniciar; todavía no se han enviado instrucciones a los modelos.';
          coActualizarControles();
        } else {
          coUI.activeId = '';
          clearInterval(coUI.sondeo); coUI.sondeo = null;
          coPintarHistorial(d.sesiones || []);
          if (coUI.lastRunId) await coCargarDetalle(coUI.lastRunId);
          coActualizarControles();
        }
      } catch { /* el siguiente sondeo puede recuperar la conexión */ }
    }, 2500);
  }

  async function abrirCowork() {
    $('coError').textContent = '';
    $('coEquipoEstado').textContent = '';
    if (!$('dlgCowork').open) $('dlgCowork').showModal();
    try {
      await coCargarEstado();
      if (coUI.activeId || coUI.iniciando) coIniciarSondeo();
    } catch (e) { $('coError').textContent = e.message; }
  }
  $('btnCowork').addEventListener('click', abrirCowork);
  $('btnCerrarCowork').addEventListener('click', () => $('dlgCowork').close());
  $('btnCoworkAgregar').addEventListener('click', () => {
    const agentes = coLeerEquipo();
    if (agentes.length >= 4 || coUI.activeId || coUI.iniciando || coUI.enCurso) return;
    agentes.push({ id: coIdNuevo(), nombre: `Agente ${agentes.length + 1}`, rol: 'especialista',
      proveedor: 'local', modelo: '', enfoque: '' });
    coPintarEquipo(agentes);
  });
  $('btnCoworkSintesis').addEventListener('click', () => {
    const agentes = coLeerEquipo();
    if (agentes.length >= 4 || agentes.some((a) => a.rol === 'sintesis') || coUI.activeId || coUI.iniciando || coUI.enCurso) return;
    const usados = new Set(agentes.map((a) => a.nombre.toLocaleLowerCase()));
    let nombre = 'Coordinador de síntesis';
    for (let n = 2; usados.has(nombre.toLocaleLowerCase()); n++) nombre = `Síntesis ${n}`;
    agentes.push({ id: coIdNuevo(), nombre, rol: 'sintesis', proveedor: 'local', modelo: '', enfoque: '' });
    coPintarEquipo(agentes);
    coActualizarControles();
    $('coEquipoEstado').textContent = 'Coordinador añadido al final. Revisa el equipo y guárdalo antes de ejecutar.';
  });
  $('btnCoworkGuardar').addEventListener('click', async () => {
    const boton = $('btnCoworkGuardar');
    boton.disabled = true; $('coEquipoEstado').textContent = 'Guardando configuración…';
    try {
      const d = await api('/api/cowork', { accion: 'guardar_agentes', agentes: coLeerEquipo() });
      coUI.data.agentes = d.agentes;
      coPintarEquipo(d.agentes);
      $('coEquipoEstado').textContent = 'Equipo guardado en el equipo local.';
    } catch (e) { $('coEquipoEstado').textContent = e.message; }
    finally { coActualizarControles(); }
  });

  function coEvento(evento) {
    if (evento.t === 'cowork_inicio') {
      coUI.activeId = evento.sesion_id;
      coUI.iniciando = false;
      coUI.lastRunId = evento.sesion_id;
      if (!evento.reanudada) { coUI.vistas.clear(); $('coPasos').replaceChildren(); }
      $('coEstado').textContent = evento.reanudada
        ? 'Reanudando la sesión: los pasos completados se conservan.'
        : `Iniciando flujo · ${evento.total} agentes en secuencia.`;
      coActualizarControles();
    } else if (evento.t === 'cowork_agente_inicio') {
      const paso = { id: evento.paso_id, nombre: evento.nombre, rol_nombre: evento.rol,
        proveedor: evento.proveedor, modelo: evento.modelo, estado: 'ejecutando',
        sistema: evento.sistema, entrada: evento.entrada, entrada_caracteres: evento.entrada_caracteres,
        entrada_sha256: evento.entrada_sha256, salida: '', salida_caracteres: 0,
        intentos: evento.intentos, intentos_previos: evento.intentos_previos };
      const anterior = coUI.vistas.get(evento.paso_id);
      const vista = coTarjetaPaso(paso, evento.numero - 1);
      if (anterior) anterior.articulo.replaceWith(vista.articulo);
      else $('coPasos').append(vista.articulo);
      coUI.vistas.set(evento.paso_id, vista);
      $('coEstado').textContent = `Agente ${evento.numero}/${evento.total}: ${evento.nombre} · ${coEtiquetaProveedor(evento.proveedor)} · ${evento.modelo}`;
    } else if (evento.t === 'cowork_token') {
      const vista = coUI.vistas.get(evento.paso_id);
      if (vista) vista.salida.textContent = (vista.salida.textContent === 'Generando…' ? '' : vista.salida.textContent) + (evento.v || '');
    } else if (evento.t === 'cowork_salida_reemplazada') {
      const vista = coUI.vistas.get(evento.paso_id);
      if (vista) vista.salida.textContent = evento.v || '';
    } else if (evento.t === 'cowork_metricas') {
      const vista = coUI.vistas.get(evento.paso_id);
      if (vista) vista.meta.textContent += ` · ${evento.metricas?.entrada_tokens || 0} tokens entrada / ${evento.metricas?.salida_tokens || 0} salida`;
    } else if (evento.t === 'cowork_aviso') {
      $('coEstado').textContent = evento.v || 'Aviso del agente.';
    } else if (evento.t === 'cowork_agente_fin') {
      const vista = coUI.vistas.get(evento.paso_id);
      if (vista) {
        vista.estadoPaso.textContent = coNombreEstado(evento.estado);
        vista.articulo.className = `co-paso co-${evento.estado}`;
        vista.salida.textContent = evento.salida || 'Sin salida.';
        vista.resumenSalida.textContent = `Salida del agente · ${evento.salida_caracteres || 0} caracteres · ${coHashCorto(evento.salida_sha256)}`;
        if (evento.error) vista.articulo.append(el('p', { class: 'error', text: evento.error }));
      }
    } else if (evento.t === 'cowork_fin') {
      coUI.activeId = '';
      coUI.iniciando = false;
      $('coEstado').textContent = `Flujo ${coNombreEstado(evento.estado).toLowerCase()}.${evento.error ? ` ${evento.error}` : ''}`;
      coActualizarControles();
    } else if (evento.t === 'cowork_error') {
      $('coError').textContent = evento.error || 'Falló el flujo Cowork.';
    }
  }

  async function coConsumirRespuesta(r) {
    if (!r.ok) {
      const d = await r.json().catch(() => ({}));
      if (r.status === 403) recargarUnaVez();
      throw new Error(d.error || `Error ${r.status}`);
    }
    const lector = r.body.getReader(); const dec = new TextDecoder(); let buf = '';
    for (;;) {
      const { done, value } = await lector.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf('\n')) >= 0) {
        const linea = buf.slice(0, i).trim(); buf = buf.slice(i + 1);
        if (linea) { try { coEvento(JSON.parse(linea)); } catch { /* evento mal formado: continúa el flujo */ } }
      }
    }
  }

  async function coEjecutarPeticion(body) {
    coUI.enCurso = true;
    coUI.iniciando = true;
    coActualizarControles();
    try {
      const r = await fetch('/api/cowork', { method: 'POST',
        headers: { 'X-Kori-Token': TOKEN, 'Content-Type': 'application/json' },
        body: JSON.stringify(body) });
      await coConsumirRespuesta(r);
    } catch (e) {
      $('coError').textContent = e.message;
    } finally {
      coUI.enCurso = false;
      coUI.iniciando = false;
      try {
        await coCargarEstado();
        if (!coUI.activeId && coUI.lastRunId) await coCargarDetalle(coUI.lastRunId);
      } catch (e) { $('coError').textContent ||= e.message; }
      if (coUI.activeId || coUI.iniciando) coIniciarSondeo();
      coActualizarControles();
    }
  }

  async function coReanudarSesion(resumen) {
    if (coUI.activeId || coUI.iniciando || coUI.enCurso || coUI.reanudarCargando) return;
    coUI.reanudarCargando = true;
    coActualizarControles();
    $('coError').textContent = '';
    try {
      const sesion = await api(`/api/cowork?id=${encodeURIComponent(resumen.id)}`);
      const pasos = sesion.pasos || [];
      const ambiguos = pasos.filter((p) => ['interrumpido', 'ejecutando'].includes(p.estado));
      const porReanudar = pasos.filter((p) => ['pendiente', 'interrumpido', 'ejecutando'].includes(p.estado));
      if (ambiguos.length && !window.confirm(
        `El paso ${ambiguos.map((p) => p.nombre).join(', ')} quedó ambiguo: Kori no puede saber si el modelo terminó antes de la interrupción. Reintentarlo puede generar otra solicitud y cargos. Los pasos completados no se repetirán. ¿Continuar?`
      )) return;
      const confirmarNube = porReanudar.some((p) => p.proveedor === 'anthropic');
      if (confirmarNube && !window.confirm(
        'La reanudación volverá a enviar el objetivo y los aportes previos a Anthropic para los pasos pendientes. Puede generar cargos. ¿Confirmas este envío ahora?'
      )) return;
      coUI.detalleCarga += 1;
      coUI.selectedId = sesion.id;
      coUI.lastRunId = sesion.id;
      coPintarFlujo(sesion);
      $('coError').textContent = '';
      $('coEstado').textContent = 'Validando los pasos que faltan; los pasos completados se conservarán.';
      await coEjecutarPeticion({ accion: 'reanudar', id: sesion.id,
        confirmar_nube: confirmarNube, confirmar_reintento_interrumpido: ambiguos.length > 0 });
    } catch (e) { $('coError').textContent = e.message; }
    finally {
      coUI.reanudarCargando = false;
      if (!coUI.enCurso) coUI.iniciando = false;
      coActualizarControles();
    }
  }

  $('btnCoworkIniciar').addEventListener('click', async () => {
    const objetivo = $('coObjetivo').value.trim();
    const equipo = coLeerEquipo();
    $('coError').textContent = '';
    if (coUI.activeId || coUI.iniciando || coUI.enCurso) { $('coError').textContent = 'Ya hay un flujo en preparación o ejecución.'; return; }
    if (!coUI.data || JSON.stringify(equipo) !== JSON.stringify(coUI.data.agentes)) {
      $('coError').textContent = 'Guarda los cambios del equipo antes de iniciar el flujo.'; return;
    }
    const necesitaNube = equipo.some((a) => a.proveedor === 'anthropic');
    const confirmarNube = $('coConfirmarNube').checked;
    if (necesitaNube && !confirmarNube) {
      $('coError').textContent = 'Confirma el envío a Anthropic o cambia esos agentes a Ollama local.'; return;
    }
    $('coEstado').textContent = 'Conectando con los agentes…';
    coInvalidarConsentimientoNube();
    await coEjecutarPeticion({ accion: 'iniciar', objetivo, confirmar_nube: confirmarNube });
  });

  $('btnCoworkDetener').addEventListener('click', async () => {
    $('btnCoworkDetener').disabled = true;
    try {
      const d = await api('/api/cowork', { accion: 'detener' });
      $('coEstado').textContent = d.mensaje || 'Detención solicitada.';
      if (d.aviso) $('coError').textContent = d.aviso;
    } catch (e) { $('coError').textContent = e.message; }
    finally { $('btnCoworkDetener').disabled = false; }
  });

  $('btnCoworkEliminar').addEventListener('click', async () => {
    const b = $('btnCoworkEliminar');
    if (!coUI.selectedId) return;
    if (b.dataset.confirmar !== '1') {
      b.dataset.confirmar = '1'; b.textContent = 'Confirmar eliminación local'; return;
    }
    b.disabled = true;
    try {
      await api('/api/cowork', { accion: 'eliminar_sesion', id: coUI.selectedId });
      coUI.selectedId = ''; $('coRegistroDetalle').replaceChildren();
      await coCargarEstado();
    } catch (e) { $('coError').textContent = e.message; }
    finally { b.disabled = false; b.dataset.confirmar = ''; b.textContent = 'Eliminar registro seleccionado'; }
  });

  };
})();
