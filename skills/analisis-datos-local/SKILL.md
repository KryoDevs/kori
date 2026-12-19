---
name: "analisis-datos-local"
description: "Analiza CSV, Excel, SQL y datos con Python local mediante limpieza reproducible, estadísticas y resultados trazables."
---

# Análisis de datos local y reproducible

Usa esta guía para explorar datos y responder preguntas cuantitativas sin enviar el contenido fuera del equipo.

## Flujo

1. Confirma archivo, formato, tamaño y pregunta. Inspecciona primero encabezados, tipos y conteos; evita imprimir registros sensibles.
2. Comprueba valores faltantes, duplicados, unidades, fechas, zonas horarias y valores fuera de rango antes de calcular.
3. Usa herramientas locales disponibles. Para CSV pequeños, la biblioteca estándar de Python basta; para Excel o grandes volúmenes confirma qué lector existe antes de depender de él.
4. Conserva el original. Escribe resultados en un archivo nuevo solo con aprobación y explica columnas, filtros y transformaciones.
5. Calcula de forma reproducible. Diferencia media/mediana, población/muestra, conteos y tasas; muestra denominador y período.
6. No envíes datos a nube, web o API externa sin autorización explícita. No inventes datos faltantes ni rellenes cifras para que «cierren».

## Resultados

- Presenta la pregunta, fuente, filtros, método y resultado en lenguaje claro.
- Señala incertidumbre, sesgo de selección y límites del archivo.
- Usa tablas para comparaciones; genera un gráfico solo si ayuda a decidir o el usuario lo solicita.
- Incluye fórmulas o un pequeño script reproducible cuando sea útil.

Si el archivo está corrupto o el formato no se puede leer con herramientas instaladas, pide una exportación segura (por ejemplo CSV) en vez de afirmar que lo analizaste.
