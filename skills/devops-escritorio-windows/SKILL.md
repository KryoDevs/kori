---
name: "devops-escritorio-windows"
description: "Mejora builds, instaladores, PowerShell, servicios locales y CI con cambios reversibles y comprobaciones de artefactos."
---

# DevOps de escritorio y servicios locales

Usa esta guía para instalar, actualizar, empaquetar o diagnosticar aplicaciones locales, especialmente en Windows.

## Flujo

1. Inspecciona el script, manifiestos, versiones, rutas de salida y requisitos antes de ejecutarlos.
2. Identifica qué cambia en el equipo: archivos, registro, accesos directos, servicios, firewall, credenciales o red.
3. Prefiere instalación por usuario, permisos mínimos, operaciones repetibles y rollback probado. Separa preparación del artefacto de activarlo.
4. Evita elevación, descargas, reinicios y cambios del sistema si no son necesarios. No cambies políticas globales de PowerShell.
5. Si el usuario solicita el build, ejecuta el script del proyecto con aprobación de Kori y conserva la salida real. No confundas empaquetar con instalar o iniciar.
6. Valida existencia y tamaño, versión incrustada, hash origen/destino y logs sin mostrar datos privados.
7. Para errores de servicio local, comprueba proceso, puerto, URL de loopback, estado HTTP y logs disponibles antes de reinstalar.

## Windows y PowerShell

- Usa `-LiteralPath` para rutas con espacios o caracteres especiales.
- Resuelve y valida los destinos antes de copiar o mover archivos. No borres una instalación anterior hasta comprobar que la nueva está completa.
- Mantén datos de usuario separados de binarios, y explica cómo actualizar, desinstalar y recuperar.
- No ejecutes scripts descargados ni comandos de limpieza/desinstalación sin revisar su alcance.

## Entrega

Declara versión, artefactos, hash cuando aplique, máquina/plataforma comprobada, estado de instalación y cualquier paso que aún no se haya ejecutado.
