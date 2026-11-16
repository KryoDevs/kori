# Kori

Asistente personal local en español con Ollama y proveedor de nube opcional. Servidor Python e interfaz web sin dependencias obligatorias.

## Ejecutar

Python **3.10+**:

```bash
python kori.py
```

En Windows también puedes usar `iniciar_kori.bat`. Para respuestas locales necesitas Ollama y un modelo con soporte de herramientas. El taller manual funciona sin inferencia.

## Taller de informes

En la barra del chat, **Taller de informes** permite:

- Crear expedientes con tema, pauta, evidencias, extensión y audiencia.
- Importar plantillas Word con campos y fuentes con referencias de origen.
- Redactar con la IA, revisar criterios, conservar versiones y comparar texto.
- Descargar Word, Markdown, TXT, HTML y PDF con LibreOffice opcional.
- Configurar perfiles de permisos y bloqueo de funciones de red.

Los extras PDF, Word avanzado y credenciales del sistema se instalan con:

```bash
python -m pip install -r requirements-documentos.txt
```

OCR, PDF de salida y corrección gramatical requieren programas locales adicionales. No se instalan automáticamente ni se garantiza corrección académica sin revisión humana.

## Documentación

- [Guía del taller, seguridad y adaptadores](GUIA_TALLER.md)
- [Uso general y Windows](LEEME.md)
- [Auditoría inicial histórica](AUDITORIA_Y_PLAN.md)

## Comprobar

```bash
python -m unittest discover -s tests -v
python evaluar_modelo.py --validar
```

Consulta la guía para análisis estático, cobertura, pruebas generativas y navegador. Los datos personales se guardan en `data/`, excluido de Git. Por defecto el servidor escucha solo en loopback; no lo expongas directamente a internet.
