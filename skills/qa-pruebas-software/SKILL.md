---
name: "qa-pruebas-software"
description: "Planifica pruebas dirigidas, reproduce bugs y mejora regresión con pytest, Jest, Playwright y evidencia de ejecución."
---

# QA y pruebas de software

Usa esta guía para depurar errores, revisar cobertura o preparar una verificación repetible. No afirmes que una prueba pasó sin observar su salida.

## Flujo

1. Identifica el proyecto y su estado con `analizar_proyecto` y `estado_git`; lee el archivo o flujo afectado antes de proponer cambios.
2. Convierte el reporte en pasos mínimos de reproducción. Separa el resultado esperado, el observado y las condiciones necesarias.
3. Revisa el runner, los comandos y las convenciones existentes. Elige la verificación dirigida más pequeña que cubra la causa.
4. Si el usuario pidió implementar, corrige la causa y prepara una regresión que falle antes y pase después cuando el cambio lo permita.
5. Ejecuta pruebas solo cuando el usuario solicite verificación o el flujo activo de Kori esté en fase de pruebas. Ejecuta comandos mediante las herramientas de Kori y espera la aprobación de su tarjeta.
6. Informa el comando exacto, el código de salida y los casos que no se ejecutaron. Si falta una dependencia, repórtalo; no instales paquetes por iniciativa propia.

## Criterios

- Prioriza una regresión determinista; evita snapshots grandes y esperas fijas cuando exista una señal de estado.
- Cubre límites relevantes: vacío, inválido, error de red, cancelación, permisos y datos duplicados, según el caso.
- Usa datos sintéticos y no copies claves, rutas privadas o filas sensibles a logs.
- Distingue lint, comprobación estática, prueba unitaria, integración y prueba visual. Una no certifica las demás.
- Si no puedes reproducir el problema, indica qué evidencia falta y entrega un siguiente paso concreto.

## Entrega

Resume causa, cambio, verificaciones observadas y límites. No inventes métricas de cobertura ni declares resuelto un fallo solo porque el código compila.
