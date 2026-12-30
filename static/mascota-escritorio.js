// Ventana nativa de la mascota (pywebview): solo el personaje + burbuja + menú de clic derecho.
// El contrato con mascota_ventana.py se conserva: window.koriActualizarEstado(estado).
// Clic / doble clic / clic derecho / teclado: todo pasa por pywebview (ApiMascota).

const imagen = document.getElementById('koriPetImagen');
const burbuja = document.getElementById('koriPetBurbuja');
const marco = document.getElementById('koriPet');
const menu = document.getElementById('koriPetMenu');
const itemChat = document.getElementById('koriPetMenuChat');
const itemDescanso = document.getElementById('koriPetMenuDescanso');
const itemOcultar = document.getElementById('koriPetMenuOcultar');
const api = window.pywebview?.api;
let ocultarBurbuja = null;

const ETIQUETAS = {
  lista: 'Kori lista',
  pensando: 'Pensando…',
  respondiendo: 'Respondiendo…',
  aprobacion: 'Esperando tu aprobación',
  error: 'Hubo un error',
  descanso: 'Descansando',
};

function mostrarBurbuja(fija = false) {
  burbuja.classList.add('visible');
  if (ocultarBurbuja) clearTimeout(ocultarBurbuja);
  if (!fija) ocultarBurbuja = setTimeout(() => burbuja.classList.remove('visible'), 2600);
}

function alternarBurbuja() {
  if (burbuja.classList.contains('visible')) burbuja.classList.remove('visible');
  else mostrarBurbuja();
}

function mostrarMenu() { menu.hidden = false; itemChat.focus(); }
function ocultarMenu() { menu.hidden = true; }

function enfocarChat() { ocultarMenu(); Promise.resolve(api?.mascota_abrir_chat?.()).catch(() => {}); }
function alternarDescanso() {
  ocultarMenu();
  const dormido = imagen.classList.contains('dormido');
  Promise.resolve(api?.mascota_actualizar_estado?.(dormido ? 'lista' : 'descanso')).catch(() => {});
}
function ocultar() { ocultarMenu(); Promise.resolve(api?.mascota_ocultar?.()).catch(() => {}); }

// window.koriActualizarEstado(estado) — llamado por mascota_ventana.py.
window.koriActualizarEstado = (estado) => {
  const estadoValido = Object.prototype.hasOwnProperty.call(ETIQUETAS, estado) ? estado : 'lista';
  marco.dataset.estado = estadoValido;
  burbuja.textContent = ETIQUETAS[estadoValido];
  itemDescanso.textContent = estadoValido === 'descanso' ? 'Despertar' : 'Descansar';
  imagen.classList.toggle('dormido', estadoValido === 'descanso');
  if (estadoValido !== 'lista') mostrarBurbuja(estadoValido === 'descanso');
};

// window.koriMascotaAviso(texto) — avisos proactivos desde la ventana principal.
window.koriMascotaAviso = (texto) => {
  burbuja.textContent = String(texto || '').slice(0, 160) || 'Aviso de Kori';
  mostrarBurbuja();
};

itemChat.addEventListener('click', enfocarChat);
itemDescanso.addEventListener('click', alternarDescanso);
itemOcultar.addEventListener('click', ocultar);

marco.addEventListener('click', (e) => { if (!menu.contains(e.target)) { ocultarMenu(); alternarBurbuja(); } });
marco.addEventListener('dblclick', enfocarChat);
marco.addEventListener('contextmenu', (e) => { e.preventDefault(); mostrarMenu(); });
marco.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') alternarBurbuja();
  if (e.key === 'c' || e.key === 'C') enfocarChat();
  if (e.key === 'd' || e.key === 'D') alternarDescanso();
  if (e.key === 'o' || e.key === 'O') ocultar();
  if (e.key === 'm' || e.key === 'M') { if (menu.hidden) mostrarMenu(); else ocultarMenu(); }
});
window.addEventListener('pywebviewready', () => mostrarBurbuja());
mostrarBurbuja();
setTimeout(() => burbuja.classList.remove('visible'), 2600);
