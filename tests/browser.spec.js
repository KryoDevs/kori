const { test, expect } = require('@playwright/test');
test('crear, versionar y descargar un informe real sin modelo', async ({ page }) => {
  const errores = []; page.on('pageerror', (e) => errores.push(e.message));
  await page.goto('/');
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
