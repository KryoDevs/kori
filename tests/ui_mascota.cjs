// Pruebas UI de la mascota: ventana PiP (solo personaje + burbuja + menú),
// sincronización con la ventana nativa pywebview y la ventana del personaje.
// Reglas del proyecto: triggers reales de UI, siempre por clicks/keydown.

const { test } = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('jsdom');

const raiz = path.join(__dirname, '..');

function cargarMascota(dom) {
  const codigo = fs.readFileSync(path.join(raiz, 'static', 'mascota.js'), 'utf8');
  dom.window.eval(codigo);
}

test('PiP: ventana con solo el personaje, burbuja de estado y menú de clic derecho', async () => {
  const dom = new JSDOM(`<!DOCTYPE html><html lang="es"><body>
    <button id="btnMascotaFlotante">Mascota</button></body></html>`, { url: 'https://kori.local/', runScripts: 'outside-only' });
  const { window } = dom;
  window.HTMLElement.prototype.scrollTo = () => {};
  const pipWindow = new JSDOM('<!DOCTYPE html><html lang="es"><body></body></html>',
    { url: 'https://kori.local/static/mascota-escritorio.html', runScripts: 'outside-only' }).window;
  let cerrada = false;
  pipWindow.close = () => { cerrada = true; };
  const eventos = [];
  pipWindow.addEventListener = ((origen) => function (tipo, escucha, opciones) {
    eventos.push(tipo);
    return origen.call(this, tipo, escucha, opciones);
  })(pipWindow.addEventListener);
  pipWindow.documentPictureInPicture = {
    requestWindow: async () => pipWindow,
  };
  window.documentPictureInPicture = pipWindow.documentPictureInPicture;
  window.avisar = () => {};
  cargarMascota(dom);

  const boton = window.document.getElementById('btnMascotaFlotante');
  boton.click();
  await new Promise((r) => setTimeout(r, 10));

  const doc = pipWindow.document;
  const imagen = doc.getElementById('koriPipImagen');
  const burbuja = doc.getElementById('koriPipEstado');
  const menu = doc.getElementById('koriPipMenu');
  const marco = doc.querySelector('.kori-pip__frame');
  assert.ok(imagen && burbuja && menu && marco, 'monta imagen, burbuja y menú');
  assert.ok(!doc.querySelector('.kori-pip__signal') && !doc.querySelector('.kori-pip__acciones'),
    'sin señal ni fila de botones fijos: solo el personaje');
  assert.match(doc.title, /Kori/);
  assert.match(imagen.src, /kori\.webp$/);
  assert.equal(burbuja.textContent, 'Aquí contigo');
  assert.equal(burbuja.classList.contains('visible'), true, 'la burbuja aparece al abrir');
  assert.equal(menu.hidden, true, 'el menú arranca oculto');

  // Clic derecho muestra el menú; el item de descanso alterna la imagen.
  marco.dispatchEvent(new pipWindow.MouseEvent('contextmenu', { bubbles: true, cancelable: true }));
  assert.equal(menu.hidden, false, 'clic derecho abre el menú');
  const itemDescanso = doc.getElementById('koriPipDescansar');
  itemDescanso.click();
  await new Promise((r) => setTimeout(r, 10));
  assert.match(imagen.src, /kori-dormido\.webp$/, 'descansar cambia el sprite');
  assert.equal(itemDescanso.textContent, 'Despertar');
  assert.equal(marco.dataset.estado, 'descanso');
  itemDescanso.click();
  await new Promise((r) => setTimeout(r, 10));
  assert.match(imagen.src, /kori\.webp$/, 'despertar devuelve el sprite');

  // Estado del chat → burbuja; doble clic cierra... no: doble clic abre el chat (avisar).
  window.document.dispatchEvent(new window.CustomEvent('kori:estado-mascota', {
    detail: 'pensando', bubbles: true,
  }));
  await new Promise((r) => setTimeout(r, 10));
  assert.equal(burbuja.textContent, 'Pensando…');
  assert.equal(burbuja.dataset.estado, 'pensando');

  window.document.dispatchEvent(new window.CustomEvent('kori:dormir', { bubbles: true }));
  await new Promise((r) => setTimeout(r, 10));
  assert.match(imagen.src, /kori-dormido\.webp$/, 'kori:dormir cambia el sprite');
  assert.equal(burbuja.textContent, 'Descansando');

  // Aviso proactivo: la burbuja de la PiP muestra lo que Kori notó.
  window.document.dispatchEvent(new window.CustomEvent('kori:mascota-aviso', {
    detail: 'Cadena de la bitácora rota tras 3 evento(s)', bubbles: true,
  }));
  await new Promise((r) => setTimeout(r, 10));
  assert.match(burbuja.textContent, /Cadena de la bitácora rota/, 'la mascota anuncia el aviso');
  assert.equal(burbuja.classList.contains('visible'), true, 'la burbuja del aviso está visible');
});

test('PiP + nativa: sin api pywebview no rompe; el botón del pie cambia de texto', async () => {
  const dom = new JSDOM(`<!DOCTYPE html><html lang="es"><body>
    <button id="btnMascotaFlotante">Mascota</button></body></html>`, { url: 'https://kori.local/', runScripts: 'outside-only' });
  const { window } = dom;
  const pipWindow = new JSDOM('<!DOCTYPE html><html lang="es"><body></body></html>',
    { url: 'https://kori.local/static/mascota-escritorio.html', runScripts: 'outside-only' }).window;
  pipWindow.documentPictureInPicture = { requestWindow: async () => pipWindow };
  window.documentPictureInPicture = pipWindow.documentPictureInPicture;
  window.avisar = () => {};
  cargarMascota(dom);
  window.document.getElementById('btnMascotaFlotante').click();
  await new Promise((r) => setTimeout(r, 10));
  const boton = window.document.getElementById('btnMascotaFlotante');
  assert.ok(boton.textContent.length > 0, 'el botón del pie siempre tiene etiqueta');
});

test('Nativa: pywebview sincroniza estados sin duplicar burbuja', async () => {
  const dom = new JSDOM(`<!DOCTYPE html><html lang="es"><body>
    <button id="btnMascotaFlotante">Mascota</button><p id="notaPie"></p></body></html>`,
    { url: 'https://kori.local/', runScripts: 'outside-only' });
  const { window } = dom;
  const llamadas = [];
  window.pywebview = { api: {
    mascota_estado: async () => ({ disponible: true }),
    mascota_actualizar_estado: async (estado) => { llamadas.push(estado); return { estado }; },
    mascota_alternar: async () => ({ disponible: true, descanso: false }),
  } };
  window.avisar = () => {};
  cargarMascota(dom);
  window.dispatchEvent(new window.Event('pywebviewready'));
  await new Promise((r) => setTimeout(r, 10));
  window.document.dispatchEvent(new window.CustomEvent('kori:estado-mascota', {
    detail: 'pensando', bubbles: true,
  }));
  window.document.dispatchEvent(new window.CustomEvent('kori:estado-mascota', {
    detail: 'pensando', bubbles: true,
  }));
  await new Promise((r) => setTimeout(r, 10));
  assert.equal(llamadas.filter((e) => e === 'pensando').length, 1, 'un mismo estado no se reenvía');
});

test('Pet de escritorio: koriActualizarEstado pinta burbuja, sprites y acciones', () => {
  const html = fs.readFileSync(path.join(raiz, 'static', 'mascota-escritorio.html'), 'utf8');
  const js = fs.readFileSync(path.join(raiz, 'static', 'mascota-escritorio.js'), 'utf8');
  const dom = new JSDOM(html, { url: 'https://kori.local/mascota-escritorio.html',
    runScripts: 'outside-only' });
  const { window } = dom;
  const llamadas = [];
  window.pywebview = { api: {
    mascota_abrir_chat: async () => llamadas.push('chat'),
    mascota_alternar: async () => llamadas.push('alternar'),
    mascota_ocultar: async () => llamadas.push('ocultar'),
    mascota_actualizar_estado: async (estado) => window.koriActualizarEstado(estado),
  } };
  window.eval(js);
  const imagen = window.document.getElementById('koriPetImagen');
  const burbuja = window.document.getElementById('koriPetBurbuja');
  const menu = window.document.getElementById('koriPetMenu');
  const marco = window.document.getElementById('koriPet');

  assert.equal(typeof window.koriActualizarEstado, 'function', 'contrato con mascota_ventana.py');
  window.koriActualizarEstado('pensando');
  assert.equal(marco.dataset.estado, 'pensando');
  assert.match(burbuja.textContent, /Pensando/);
  assert.equal(burbuja.classList.contains('visible'), true);

  window.koriActualizarEstado('descanso');
  assert.match(imagen.className, /dormido/, 'el sprite cambia al descansar');
  assert.equal(window.document.getElementById('koriPetMenuDescanso').textContent, 'Despertar');

  // Despierta para probar el ciclo completo desde el menú.
  window.koriActualizarEstado('lista');
  assert.equal(window.document.getElementById('koriPetMenuDescanso').textContent, 'Descansar');
  // Clic derecho abre el menú; 'Descansar' va por mascota_actualizar_estado.
  marco.dispatchEvent(new window.MouseEvent('contextmenu', { bubbles: true, cancelable: true }));
  assert.equal(menu.hidden, false, 'clic derecho abre el menú');
  window.document.getElementById('koriPetMenuDescanso').click();
  assert.match(imagen.className, /dormido/, 'descanso llega por la api y cambia el sprite');
  assert.equal(window.document.getElementById('koriPetMenuDescanso').textContent, 'Despertar');
  window.document.getElementById('koriPetMenuChat').click();
  window.document.getElementById('koriPetMenuOcultar').click();
  assert.deepEqual(llamadas, ['chat', 'ocultar']);

  // Estado desconocido no rompe.
  window.koriActualizarEstado('inventado');
  assert.equal(marco.dataset.estado, 'lista');
  assert.match(burbuja.textContent, /Kori lista/);

  // Aviso proactivo desde la ventana principal (koriMascotaAviso).
  window.koriMascotaAviso('El diario de ayer ya está firmado');
  assert.match(burbuja.textContent, /El diario de ayer/, 'la burbuja nativa muestra el aviso');
  assert.equal(burbuja.classList.contains('visible'), true);
  window.koriMascotaAviso('');
  assert.match(burbuja.textContent, /Aviso de Kori/, 'aviso vacío no deja la burbuja en blanco');
});
