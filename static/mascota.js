/* Ventana flotante de Kori mediante Document Picture-in-Picture. */
(() => {
  'use strict';

  const boton = document.getElementById('btnMascotaFlotante');
  const nota = document.getElementById('notaPie');
  let ventanaMascota = null;
  let aperturaPendiente = false;
  let dormida = false;
  let temporizadorBurbujaPip = null;
  const mostrarBurbujaPip = (fija = false) => {
    const burbuja = ventanaMascota?.document.getElementById('koriPipEstado');
    if (!burbuja) return;
    burbuja.classList.add('visible');
    if (temporizadorBurbujaPip) clearTimeout(temporizadorBurbujaPip);
    if (!fija) temporizadorBurbujaPip = setTimeout(() => burbuja.classList.remove('visible'), 2600);
  };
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
    const burbuja = ventanaMascota?.document.getElementById('koriPipEstado');
    const marco = ventanaMascota?.document.querySelector('.kori-pip__frame');
    const itemDescanso = ventanaMascota?.document.getElementById('koriPipDescansar');
    if (!imagen || !burbuja || !marco) return;
    imagen.src = new URL(dormida ? 'img/kori-dormido.webp' : 'img/kori.webp', location.href).href;
    imagen.alt = dormida ? 'Kori dormido' : 'Kori, tu mascota (clic: estado · doble clic: chat · clic derecho: menú)';
    imagen.classList.toggle('descansando', dormida);
    burbuja.textContent = dormida ? 'Descansando' : (etiquetasEstado[estadoChat] || etiquetasEstado.lista);
    burbuja.dataset.estado = dormida ? 'descanso' : estadoChat;
    marco.dataset.estado = dormida ? 'descanso' : estadoChat;
    if (itemDescanso) itemDescanso.textContent = dormida ? 'Despertar' : 'Descansar';
    mostrarBurbujaPip(dormida);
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
    const frame = doc.createElement('section');
    frame.className = 'kori-pip__frame';
    frame.dataset.estado = 'lista';
    frame.tabIndex = 0;
    const escenario = doc.createElement('div');
    escenario.className = 'kori-pip__stage';
    const imagen = doc.createElement('img');
    imagen.className = 'kori-pip__image';
    imagen.id = 'koriPipImagen';
    imagen.draggable = false;
    escenario.append(imagen);
    const burbuja = doc.createElement('p');
    burbuja.className = 'kori-pip__estado';
    burbuja.id = 'koriPipEstado';
    burbuja.setAttribute('aria-live', 'polite');
    const menu = doc.createElement('div');
    menu.className = 'kori-pip__menu';
    menu.id = 'koriPipMenu';
    menu.hidden = true;
    const itemChat = doc.createElement('button');
    itemChat.type = 'button';
    itemChat.textContent = 'Abrir el chat';
    const descanso = doc.createElement('button');
    descanso.type = 'button';
    descanso.id = 'koriPipDescansar';
    const ocultar = doc.createElement('button');
    ocultar.type = 'button';
    ocultar.textContent = 'Ocultar mascota';
    menu.append(itemChat, descanso, ocultar);
    frame.append(escenario, burbuja, menu);
    marco.append(frame);
    doc.body.replaceChildren(marco);

    const enfocarChat = () => {
      window.focus();
      const entrada = document.getElementById('entrada');
      if (entrada) entrada.focus();
      else avisar('Kori está dormida. Pulsa Ctrl+Alt+K para volver a abrirla.');
    };
    const alternarBurbuja = () => {
      if (burbuja.classList.contains('visible')) {
        if (temporizadorBurbujaPip) clearTimeout(temporizadorBurbujaPip);
        burbuja.classList.remove('visible');
      } else mostrarBurbujaPip();
    };
    const mostrarMenu = () => { menu.hidden = false; itemChat.focus(); };
    const ocultarMenu = () => { menu.hidden = true; };

    descanso.addEventListener('click', () => { dormida = !dormida; imagenes(); });
    itemChat.addEventListener('click', enfocarChat);
    ocultar.addEventListener('click', () => ventanaMascota?.close());
    frame.addEventListener('click', (e) => { if (!menu.contains(e.target)) { ocultarMenu(); alternarBurbuja(); } });
    frame.addEventListener('dblclick', enfocarChat);
    frame.addEventListener('contextmenu', (e) => { e.preventDefault(); ocultarMenu(); mostrarMenu(); });
    frame.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') alternarBurbuja();
      if (e.key === 'm' || e.key === 'M') { menu.hidden ? mostrarMenu() : ocultarMenu(); }
    });
    // Arrastre del personaje dentro de la ventana (posición persistente).
    const clave = 'kori-mascota-pip';
    try {
      const guardado = JSON.parse(localStorage.getItem(clave) || '{}');
      if (guardado.x != null) imagen.style.translate = `${guardado.x}px ${guardado.y || 0}px`;
    } catch { /* posición por defecto */ }
    let arrastre = null;
    frame.addEventListener('pointerdown', (e) => {
      if (e.button !== 0 || menu.contains(e.target)) return;
      arrastre = { x: e.clientX, y: e.clientY, dx: 0, dy: 0, movio: false };
    });
    ventana.addEventListener('pointermove', (e) => {
      if (!arrastre) return;
      arrastre.dx = e.clientX - arrastre.x;
      arrastre.dy = e.clientY - arrastre.y;
      if (Math.abs(arrastre.dx) + Math.abs(arrastre.dy) > 6) {
        arrastre.movio = true;
        imagen.style.translate = `${arrastre.dx}px ${arrastre.dy}px`;
      }
    });
    ventana.addEventListener('pointerup', () => {
      if (!arrastre) return;
      if (arrastre.movio) {
        try { localStorage.setItem(clave, JSON.stringify({ x: arrastre.dx, y: arrastre.dy })); } catch { /* sin almacenamiento */ }
      }
      arrastre = null;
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
        width: 210,
        height: 240,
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
  window.addEventListener('kori:mascota-aviso', (evento) => {
    const texto = String(evento.detail || '').slice(0, 160);
    if (!texto || !ventanaMascota || ventanaMascota.closed) return;
    const burbuja = ventanaMascota.document.getElementById('koriPipEstado');
    if (!burbuja) return;
    burbuja.textContent = texto;
    mostrarBurbujaPip();
  });
  window.addEventListener('kori:dormir', () => {
    if (mascotaNativa.disponible && apiNativa()?.mascota_actualizar_estado) {
      apiNativa().mascota_actualizar_estado('descanso').catch(() => {});
    }
    dormida = true;
    imagenes();
  });
})();
