/* Ventana flotante de Kori mediante Document Picture-in-Picture. */
(() => {
  'use strict';

  const boton = document.getElementById('btnMascotaFlotante');
  const nota = document.getElementById('notaPie');
  let ventanaMascota = null;
  let aperturaPendiente = false;
  let dormida = false;
  let estadoChat = 'lista';
  let mascotaNativa = { disponible: false, visible: false };
  const etiquetasEstado = {
    lista: 'Aquí contigo', pensando: 'Pensando…', respondiendo: 'Te está respondiendo',
    aprobacion: 'Espera tu aprobación', error: 'Revisa la conexión',
  };

  if (!boton) return;

  const avisar = (texto) => { if (nota) nota.textContent = texto; };
  const imagenes = () => {
    const imagen = ventanaMascota?.document.getElementById('koriPipImagen');
    const estado = ventanaMascota?.document.getElementById('koriPipEstado');
    const accion = ventanaMascota?.document.getElementById('koriPipDescansar');
    const senal = ventanaMascota?.document.querySelector('.kori-pip__signal');
    const marco = ventanaMascota?.document.querySelector('.kori-pip__frame');
    if (!imagen || !estado || !accion) return;
    imagen.src = new URL(dormida ? 'img/kori-dormido.webp' : 'img/kori.webp', location.href).href;
    imagen.alt = dormida ? 'Kori dormido' : 'Kori, mapache con polerón negro y cable de red';
    imagen.classList.toggle('descansando', dormida);
    estado.textContent = dormida ? 'Descansando' : (etiquetasEstado[estadoChat] || etiquetasEstado.lista);
    if (senal) senal.dataset.estado = dormida ? 'descanso' : estadoChat;
    if (marco) marco.dataset.estado = dormida ? 'descanso' : estadoChat;
    accion.textContent = dormida ? 'Despertar' : 'Descansar';
    accion.setAttribute('aria-label', dormida ? 'Despertar a Kori' : 'Poner a Kori a descansar');
  };

  const sincronizarBoton = () => {
    const abierta = mascotaNativa.disponible ? mascotaNativa.visible : !!ventanaMascota && !ventanaMascota.closed;
    boton.setAttribute('aria-pressed', String(abierta));
    boton.setAttribute('aria-label', abierta ? 'Cerrar la ventana flotante de Kori' : 'Mostrar a Kori en una ventana flotante');
    boton.title = abierta ? 'Cerrar la ventana flotante de Kori' : 'Mantener a Kori visible sobre otras ventanas';
  };

  function montarVentana(ventana) {
    const doc = ventana.document;
    doc.title = 'Kori';
    doc.documentElement.lang = 'es';
    doc.documentElement.dataset.theme = document.documentElement.dataset.theme || 'light';
    doc.body.className = 'kori-pip-body';

    const css = doc.createElement('link');
    css.rel = 'stylesheet';
    css.href = new URL('app.css', location.href).href;
    doc.head.append(css);

    const marco = doc.createElement('main');
    marco.className = 'kori-pip';
    marco.setAttribute('aria-label', 'Mascota flotante Kori');
    const marcoInterior = doc.createElement('section');
    marcoInterior.className = 'kori-pip__frame';
    const cabecera = doc.createElement('header');
    cabecera.className = 'kori-pip__header';
    const cabeza = doc.createElement('img');
    cabeza.src = new URL('img/kori-cabeza.webp', location.href).href;
    cabeza.alt = '';
    const identidad = doc.createElement('span');
    identidad.className = 'kori-pip__identity';
    const nombre = doc.createElement('strong');
    nombre.textContent = 'Kori';
    const descripcion = doc.createElement('small');
    descripcion.textContent = 'Tu compañera de escritorio';
    identidad.append(nombre, descripcion);
    const senal = doc.createElement('span');
    senal.className = 'kori-pip__signal';
    senal.setAttribute('aria-hidden', 'true');
    cabecera.append(cabeza, identidad, senal);

    const escenario = doc.createElement('div');
    escenario.className = 'kori-pip__stage';
    const imagen = doc.createElement('img');
    imagen.className = 'kori-pip__image';
    imagen.id = 'koriPipImagen';
    escenario.append(imagen);

    const estado = doc.createElement('p');
    estado.className = 'kori-pip__estado';
    estado.id = 'koriPipEstado';
    estado.setAttribute('aria-live', 'polite');
    const acciones = doc.createElement('div');
    acciones.className = 'kori-pip__acciones';
    const dormir = doc.createElement('button');
    dormir.className = 'btn primario';
    dormir.id = 'koriPipDescansar';
    dormir.type = 'button';
    const abrirChat = doc.createElement('button');
    abrirChat.className = 'btn linea';
    abrirChat.id = 'koriPipChat';
    abrirChat.type = 'button';
    abrirChat.textContent = 'Abrir chat';
    acciones.append(dormir, abrirChat);
    marcoInterior.append(cabecera, escenario, estado, acciones);
    marco.append(marcoInterior);
    doc.body.replaceChildren(marco);

    doc.getElementById('koriPipDescansar').addEventListener('click', () => {
      dormida = !dormida;
      imagenes();
    });
    doc.getElementById('koriPipChat').addEventListener('click', () => {
      window.focus();
      const entrada = document.getElementById('entrada');
      if (entrada) entrada.focus();
      else avisar('Kori está dormida. Pulsa Ctrl+Alt+K para volver a abrirla.');
    });
    imagenes();
    ventana.addEventListener('pagehide', () => {
      if (ventanaMascota !== ventana) return;
      ventanaMascota = null;
      sincronizarBoton();
      avisar('Cerraste la mascota flotante.');
    }, { once: true });
  }

  const apiNativa = () => window.pywebview?.api;
  window.addEventListener('pywebviewready', async () => {
    try {
      if (apiNativa()?.mascota_estado) mascotaNativa = await apiNativa().mascota_estado();
      sincronizarBoton();
    } catch { /* Si la ventana nativa no está disponible, se conserva el modo PiP. */ }
  });
  window.addEventListener('kori:mascota-nativa', (evento) => {
    if (!evento.detail || typeof evento.detail.visible !== 'boolean') return;
    mascotaNativa = evento.detail;
    sincronizarBoton();
  });

  boton.addEventListener('click', async () => {
    if (aperturaPendiente) return;
    if (mascotaNativa.disponible && apiNativa()?.mascota_alternar) {
      aperturaPendiente = true;
      boton.disabled = true;
      try {
        mascotaNativa = await apiNativa().mascota_alternar();
        sincronizarBoton();
        avisar(mascotaNativa.visible ? 'Kori está en tu escritorio.' : 'Mascota oculta. Puedes volver a mostrarla con este botón.');
      } catch {
        avisar('No pude cambiar la visibilidad de la mascota. Vuelve a intentarlo.');
      } finally {
        aperturaPendiente = false;
        boton.disabled = false;
      }
      return;
    }
    if (ventanaMascota && !ventanaMascota.closed) {
      ventanaMascota.close();
      return;
    }
    if (!window.documentPictureInPicture?.requestWindow) {
      avisar('Tu navegador no ofrece la ventana flotante de Kori. Prueba Chrome o Edge de escritorio actualizado.');
      return;
    }
    aperturaPendiente = true;
    boton.disabled = true;
    try {
      ventanaMascota = await window.documentPictureInPicture.requestWindow({
        width: 300,
        height: 420,
        preferInitialWindowPlacement: true,
      });
      montarVentana(ventanaMascota);
      sincronizarBoton();
      avisar('Kori está flotando sobre tus ventanas.');
    } catch {
      ventanaMascota?.close();
      ventanaMascota = null;
      sincronizarBoton();
      avisar('No pude abrir la ventana flotante. Vuelve a intentarlo desde el botón de Kori.');
    } finally {
      aperturaPendiente = false;
      boton.disabled = false;
    }
  });

  window.addEventListener('kori:tema', (evento) => {
    if (ventanaMascota && !ventanaMascota.closed) {
      ventanaMascota.document.documentElement.dataset.theme = evento.detail === 'dark' ? 'dark' : 'light';
    }
  });
  window.addEventListener('kori:estado-mascota', (evento) => {
    const nuevo = evento.detail;
    if (!Object.hasOwn(etiquetasEstado, nuevo)) return;
    const cambio = estadoChat !== nuevo;
    estadoChat = nuevo;
    if (cambio && mascotaNativa.disponible && apiNativa()?.mascota_actualizar_estado) {
      apiNativa().mascota_actualizar_estado(nuevo).catch(() => {});
    }
    if (nuevo !== 'lista') dormida = false;
    imagenes();
  });
  window.addEventListener('kori:dormir', () => {
    if (mascotaNativa.disponible && apiNativa()?.mascota_actualizar_estado) {
      apiNativa().mascota_actualizar_estado('descanso').catch(() => {});
    }
    dormida = true;
    imagenes();
  });
})();
