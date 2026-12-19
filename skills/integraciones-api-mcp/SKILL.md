---
name: "integraciones-api-mcp"
description: "Diseña y diagnostica REST, OpenAPI, OAuth, webhooks, MCP y SDKs con contratos, límites y permisos claros."
---

# Integración de APIs y MCP

Usa esta guía para crear o reparar una conexión entre Kori, una aplicación, un proveedor de IA o un servidor MCP.

## Flujo

1. Inspecciona el cliente, la URL base, la documentación vigente, el esquema y los puntos de configuración existentes.
2. Cuando haya internet, consulta primero la documentación oficial del proveedor y registra versión, autenticación, límites y formato de streaming. En modo sin internet, dilo y no presentes memoria como verificación actual.
3. Dibuja el ciclo real: origen de credenciales → petición → validación → respuesta/error → cancelación/reintento. Define timeout, límites de cuerpo y comportamiento ante 401, 403, 404, 429 y 5xx.
4. Prueba primero una operación de lectura segura con `probar_http` o el diagnóstico específico. No uses una llamada de escritura, envío de correo, publicación o consumo facturable sin aprobación explícita.
5. Mantén las credenciales en variables de entorno, almacén seguro o cabeceras autorizadas. Nunca las pongas en URLs, ejemplos reales, logs o respuestas de error.
6. Para MCP, explica qué herramientas son de lectura y cuáles cambian estado. No expongas escritura/ejecución sin aprobación y contexto limitado al proyecto.
7. Implementa el menor cambio dentro de la arquitectura actual y documenta request/response, alcance y forma de desconectar la integración.

## Calidad de conexión

- Distingue «configurado», «servidor accesible», «clave aceptada», «modelo disponible» y «generación verificada».
- Trata como éxito solo una respuesta que cumple el esquema esperado. Un HTTP 200 con JSON roto, modelo ausente o stream vacío no es una conexión funcional.
- Reintenta solo errores transitorios; usa backoff acotado y evita duplicar operaciones no idempotentes.
- No envíes historial, adjuntos ni datos locales a otra IA sin describir qué saldrá del equipo y pedir consentimiento cuando corresponda.
- No prometas compatibilidad universal: verifica streaming, llamadas a herramientas, cancelación y formatos por backend.

## Entrega

Incluye proveedor y endpoint sin secretos, evidencia observable, capacidades verificadas, errores reproducibles y límites pendientes.
