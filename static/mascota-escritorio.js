/* Ventana nativa independiente de Document Picture-in-Picture. */
(() => {
  'use strict';
  const marco = document.querySelector('.mascota');
  const imagen = document.getElementById('mascotaImagen');
  const estado = document.getElementById('mascotaEstado');
  const descanso = document.getElementById('mascotaDescanso');
  const textos = { lista: 'Aquí contigo', pensando: 'Pensando…', respondiendo: 'Respondiendo…',
    aprobacion: 'Espera tu aprobación', error: 'Revisa la conexión' };
  let estadoChat = 'lista';
  let dormida = false;
  function pintar() {
    marco.dataset.estado = dormida ? 'descanso' : estadoChat;
    imagen.src = dormida ? 'img/kori-dormido.webp' : 'img/kori.webp';
    imagen.alt = dormida ? 'Kori descansando' : 'Kori, tu mascota de escritorio';
    estado.textContent = dormida ? 'Descansando' : textos[estadoChat];
    descanso.textContent = dormida ? 'Despertar' : 'Descansar';
  }
  window.koriActualizarEstado = (nuevo) => {
    if (nuevo === 'descanso') { dormida = true; pintar(); return; }
    if (!Object.hasOwn(textos, nuevo)) return;
    estadoChat = nuevo;
    if (nuevo !== 'lista') dormida = false;
    pintar();
  };
  descanso.addEventListener('click', () => { dormida = !dormida; pintar(); });
  document.getElementById('mascotaChat').addEventListener('click', () => window.pywebview?.api.mascota_abrir_chat());
  document.getElementById('mascotaOcultar').addEventListener('click', () => window.pywebview?.api.mascota_ocultar());
  pintar();
})();
