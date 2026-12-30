const { test, expect } = require('@playwright/test');
test('crear, versionar y descargar un informe real sin modelo', async ({ page }) => {
  const errores = []; page.on('pageerror', (e) => errores.push(e.message));
  await page.goto('/');
  await page.locator('#menuHerramientas summary').click();
  await page.getByRole('button', { name: 'Taller de informes', exact: true }).click();
  await page.getByText('Nuevo informe guiado', { exact: true }).click();
  await page.locator('#tlNombre').fill('Laboratorio de redes');
  await page.locator('#tlTema').fill('OSPF');
  await page.getByRole('button', { name: 'Crear expediente', exact: true }).click();
  await expect(page.locator('#tlEstado')).toContainText('Expediente creado');
  await page.locator('#tlEditor').fill('# Informe\n## Introducción\nResultados medidos: dos vecinos.');
  await page.getByRole('button', { name: 'Guardar nueva versión', exact: true }).click();
  await expect(page.locator('#tlEstado')).toContainText('Nueva versión guardada');
  const descarga = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Descargar versión guardada', exact: true }).click();
  expect((await descarga).suggestedFilename()).toBe('informe.docx');
  expect(errores).toEqual([]);
});

test('dashboard con carga real, barra compacta y composición móvil', async ({ page }, testInfo) => {
  const errores = []; page.on('pageerror', (e) => errores.push(e.message));
  await page.goto('/');
  await expect(page.locator('#inicioListaTareas')).toContainText('Todo despejado');
  await expect(page.locator('#inicioListaConversaciones')).toContainText('Aún no hay conversaciones');

  await page.locator('#tareaTitulo').fill('Revisar el diseño en navegador');
  await page.locator('#formTarea button[type="submit"]').click();
  await expect(page.locator('#inicioListaTareas')).toContainText('Revisar el diseño en navegador');
  await expect(page.locator('#inicioPendientes')).toHaveText('1');

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.screenshot({ path: testInfo.outputPath('dashboard-escritorio.png'), fullPage: true });
  await page.getByRole('button', { name: 'Cambiar a tema oscuro', exact: true }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');

  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.locator('#btnGuia')).toBeInViewport();
  await expect(page.locator('#menuHerramientas summary')).toBeInViewport();
  await page.locator('#btnInicioVerTareas').click();
  await expect(page.locator('#lado')).toHaveClass(/abierto/);
  await expect(page.locator('#panelTareas')).toBeVisible();
  // El panel lateral cubre la barra: se cierra tocando el área del chat.
  await page.mouse.click(380, 400);
  await expect(page.locator('#lado')).not.toHaveClass(/abierto/);
  await page.locator('#menuHerramientas summary').click();
  await expect(page.locator('#menuHerramientas')).toHaveAttribute('open', '');
  await page.locator('#menuHerramientas #btnTransparencia').click();
  await expect(page.locator('#menuHerramientas')).not.toHaveAttribute('open', '');
  await expect(page.locator('#dlgTransparencia')).toBeVisible();
  await page.locator('#btnCerrarTransparencia').click();
  await page.screenshot({ path: testInfo.outputPath('dashboard-movil.png'), fullPage: true });
  const ancho = await page.evaluate(() => ({
    documento: document.documentElement.scrollWidth,
    ventana: window.innerWidth,
    desplazamiento: window.scrollX,
    desbordados: [...document.querySelectorAll('body *')].map((el) => {
      const caja = el.getBoundingClientRect();
      return { elemento: el.tagName, id: el.id, clase: String(el.className), derecha: Math.round(caja.right + window.scrollX), ancho: Math.round(caja.width) };
    }).filter((el) => el.ancho && el.derecha > window.innerWidth + 1).slice(0, 25),
  }));
  expect(ancho.documento, JSON.stringify({ desplazamiento: ancho.desplazamiento, desbordados: ancho.desbordados })).toBeLessThanOrEqual(ancho.ventana);
  expect(errores).toEqual([]);
});


test('movimiento reducido desactiva el cursor y las animaciones de la mascota', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  const animaciones = await page.evaluate(() => {
    const cursor = document.createElement('div');
    cursor.className = 'escribiendo';
    document.body.append(cursor);
    const marco = document.createElement('div');
    marco.className = 'kori-pip__frame';
    marco.dataset.estado = 'pensando';
    marco.innerHTML = '<img class="kori-pip__image">';
    document.body.append(marco);
    return {
      cursor: getComputedStyle(cursor, '::after').animationName,
      mascota: getComputedStyle(marco.firstElementChild).animationName,
      portada: getComputedStyle(document.querySelector('.inicio-personaje img')).animationName,
    };
  });
  expect(animaciones).toEqual({ cursor: 'none', mascota: 'none', portada: 'none' });
});


test('mascota de escritorio muestra estados, descanso y respeta movimiento reducido', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.addInitScript(() => {
    window.accionesMascota = [];
    window.pywebview = { api: {
      mascota_abrir_chat: () => window.accionesMascota.push('chat'),
      mascota_ocultar: () => window.accionesMascota.push('ocultar'),
      mascota_actualizar_estado: (estado) => window.koriActualizarEstado(estado),
    } };
  });
  await page.setViewportSize({ width: 220, height: 260 });
  await page.goto('/mascota-escritorio.html');
  await expect(page.locator('#koriPetBurbuja')).toHaveText('Kori lista');
  await expect(page.locator('#koriPetImagen')).toHaveCSS('animation-name', 'none');
  await page.locator('#koriPet').click({ button: 'right' });
  await page.getByRole('button', { name: 'Descansar' }).click();
  await expect(page.locator('#koriPetBurbuja')).toHaveText('Descansando');
  await page.evaluate(() => window.koriActualizarEstado('pensando'));
  await expect(page.locator('#koriPetBurbuja')).toHaveText('Pensando…');
  await page.locator('#koriPet').click({ button: 'right' });
  await page.getByRole('button', { name: 'Abrir el chat' }).click();
  await page.locator('#koriPet').click({ button: 'right' });
  await page.getByRole('button', { name: 'Ocultar mascota' }).click();
  expect(await page.evaluate(() => window.accionesMascota)).toEqual(['chat', 'ocultar']);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(220);
});

test('preferencias del chat se guardan y se muestran al reabrir ajustes', async ({ page }) => {
  await page.goto('/');
  await page.locator('#btnAjustes').click();
  await page.locator('#ajIdiomaRespuesta').selectOption('en');
  await page.locator('#ajDetalleRespuesta').selectOption('breve');
  await page.locator('#btnGuardarRespuesta').click();
  await expect(page.locator('#ajRespuestaEstado')).toContainText('Preferencias guardadas');
  await page.locator('#btnCerrarAjustes').click();
  await page.locator('#btnAjustes').click();
  await expect(page.locator('#ajIdiomaRespuesta')).toHaveValue('en');
  await expect(page.locator('#ajDetalleRespuesta')).toHaveValue('breve');
  await page.locator('#ajIdiomaRespuesta').selectOption('es');
  await page.locator('#ajDetalleRespuesta').selectOption('normal');
  await page.locator('#btnGuardarRespuesta').click();
  await expect(page.locator('#ajRespuestaEstado')).toContainText('Preferencias guardadas');
});

test('proveedor compatible muestra modelos y pide confirmación para generar', async ({ page }) => {
  let generaciones = 0;
  await page.route('**/api/proveedores/probar', async (route) => route.fulfill({ json: {
    ok: false, advertencia: true, detalle: 'Falta una API key',
    modelos: ['openrouter/free', 'demo/modelo:free', 'demo/pago'],
  } }));
  await page.route('**/api/proveedores/probar-generacion', async (route) => {
    generaciones++;
    const body = route.request().postDataJSON();
    expect(body.confirmar).toBe(true);
    expect(body.compatible_modelo).toBe('demo/modelo:free');
    await route.fulfill({ json: { ok: true, detalle: 'Respuesta en streaming recibida.' } });
  });
  await page.goto('/');
  await page.locator('#btnAjustes').click();
  await expect(page.locator('#ajModelo option').first()).toBeAttached();
  await page.locator('#ajPresetCompatible').selectOption('openrouter');
  await expect(page.locator('#ajObtenerClave')).toHaveAttribute('href', 'https://openrouter.ai/settings/keys');
  await expect(page.locator('#ajCompatibleUrl')).toHaveCSS('border-radius', '8px');
  await page.locator('#btnProbarCompatible').click();
  await expect(page.locator('#ajPruebaCompatible')).toContainText('Falta una API key');
  await page.locator('#ajListaModelos').selectOption('demo/modelo:free');
  await expect(page.locator('#ajCompatibleModelo')).toHaveValue('demo/modelo:free');
  await page.locator('#btnProbarGeneracion').click();
  await expect(page.locator('#avisoTexto')).toContainText('generar cargos');
  await page.locator('#avisoNo').click();
  expect(generaciones).toBe(0);
  await page.locator('#btnProbarGeneracion').click();
  await page.locator('#avisoSi').click();
  await expect(page.locator('#ajPruebaCompatible')).toContainText('streaming recibida');
  expect(generaciones).toBe(1);
});

test('leer pantalla: imagen elegida, OCR simulado y borrador sin envío', async ({ page }) => {
  let ocr = 0, chats = 0;
  await page.route('**/api/pantalla/ocr', async (route) => {
    ocr++;
    const body = route.request().postDataJSON();
    expect(body.confirmar).toBe(true);
    expect(body.datos.length).toBeGreaterThan(0);
    await route.fulfill({ json: { texto: 'Texto reconocido de prueba', truncado: false } });
  });
  await page.route('**/api/chat', async (route) => { chats++; await route.abort(); });
  await page.goto('/');
  await page.locator('#menuHerramientas summary').click();
  await page.locator('#btnPantalla').click();
  await expect(page.locator('#dlgPantalla')).toBeVisible();
  await expect(page.locator('#btnOcrPantalla')).toBeDisabled();
  const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII=', 'base64');
  await page.locator('#pantallaArchivo').setInputFiles({ name: 'captura.png', mimeType: 'image/png', buffer: png });
  await expect(page.locator('#pantallaVista')).toBeVisible();
  expect(ocr).toBe(0);
  await page.locator('#btnOcrPantalla').click();
  await expect(page.locator('#pantallaTexto')).toHaveValue('Texto reconocido de prueba');
  await page.locator('#btnUsarPantalla').click();
  await expect(page.locator('#entrada')).toHaveValue(/Texto reconocido de prueba/);
  await expect(page.locator('#dlgPantalla')).not.toBeVisible();
  expect(ocr).toBe(1);
  expect(chats).toBe(0);
});

test('puntero manual: vista previa, parada y aprobación simuladas', async ({ page }) => {
  let preparaciones = 0, movimientos = 0, paradas = 0;
  await page.route('**/api/puntero/preparar', async route => {
    preparaciones++;
    const { x, y } = route.request().postDataJSON();
    await route.fulfill({ json: { id: `plan-${preparaciones}`, x, y, limites: [-100, 0, 2020, 1080], espera_segundos: 5, vigencia_segundos: 30 } });
  });
  await page.route('**/api/puntero/cancelar', async route => { paradas++; await route.fulfill({ json: { cancelado: true } }); });
  await page.route('**/api/puntero/ejecutar', async route => {
    movimientos++;
    expect(route.request().postDataJSON()).toEqual({ id: 'plan-2', confirmar: true });
    await route.fulfill({ json: { estado: 'movimiento_solicitado', x: -10, y: 40 } });
  });
  await page.goto('/');
  await page.locator('#menuHerramientas summary').click();
  await page.locator('#btnPuntero').click();
  await page.locator('#punteroX').fill('-10');
  await page.locator('#punteroY').fill('40');
  await page.locator('#btnPrepararPuntero').click();
  await expect(page.locator('#punteroEstado')).toContainText('(-10, 40)');
  expect(movimientos).toBe(0);
  await page.locator('#btnDetenerPuntero').click();
  await expect(page.locator('#punteroEstado')).toContainText('detenida');
  expect(paradas).toBe(1);
  await page.locator('#btnPrepararPuntero').click();
  await expect(page.locator('#btnAprobarPuntero')).toBeEnabled();
  await page.locator('#btnAprobarPuntero').click();
  await expect(page.locator('#punteroEstado')).toContainText('Windows recibió');
  expect(movimientos).toBe(1);
});
