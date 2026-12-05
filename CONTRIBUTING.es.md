# Cómo contribuir a Spud & Ship

Gracias por ayudar. English: [CONTRIBUTING.md](CONTRIBUTING.md).

¿Nuevo en el curso? Empieza en la página [Empieza aquí](https://iamorris00.github.io/Spud-Ship/es/start/).

## Reportar un problema en una lección

Lo más rápido: en cualquier lección, haz clic en **Comentarios sobre esta página**, debajo del título. Se abre un issue de GitHub con la URL de la página, tu ruta y el idioma ya rellenados. Necesitas una cuenta gratuita de GitHub.

También puedes abrir directamente el [formulario de comentarios](https://github.com/iamorris00/Spud-Ship/issues/new?template=lesson-feedback.yml). Cuéntanos:

- la página y el número de paso (1–10) o la frase;
- qué fue confuso o incorrecto, y qué esperabas;
- el tipo de problema, según los cuatro tipos de corrección del curso: **CODE**, **ENG**, **STAT**, **AI** (ver [PROGRAM.md §2](PROGRAM.md)), u *otro* para texto confuso, erratas, enlaces rotos y diseño.

Nunca pegues datos confidenciales de tu empresa en un issue.

## Aportar un error real de un agente (Galería de críticas)

Cada laboratorio incluye una sesión de un agente con errores sembrados para que los alumnos los encuentren, y la [Galería de críticas](https://iamorris00.github.io/Spud-Ship/es/critiques/) los reúne (PROGRAM.md §4). Un error real que un agente cometió en trabajo petrolero es la contribución más útil.

1. Abre el [formulario de error de agente](https://github.com/iamorris00/Spud-Ship/issues/new?template=agent-mistake.yml).
2. **Anonimiza.** Quita nombres de empresa, campo, pozo, cliente y personas, coordenadas y todo lo confidencial.
3. **Etiquétalo** con un tipo: CODE, ENG, STAT o AI.
4. **Aporta la evidencia**: qué ejecutaste o revisaste que muestra que está mal (un comando y su salida, un gráfico, una referencia, una regla de campo). Una afirmación sin evidencia es en sí un error de tipo AI.
5. **No nombres el producto del agente.** Los errores tratan del dominio y del método, no de las manías de un producto, así siguen valiendo cuando los agentes cambian.

Los mantenedores convierten los reportes aceptados en una entrada de `critique.json` (esquema en [labs/README.md](labs/README.md)). Si prefieres abrir tú un pull request, sigue ese esquema y pon `provenance` en `recorded`.

## Escribir o editar un laboratorio

Lee primero:

- [AGENTS.md](AGENTS.md): convenciones petroleras (unidades, referencia de profundidad, nulos, límites físicos, particiones por pozo), el presupuesto de disco y las comprobaciones.
- [PROGRAM.md §1](PROGRAM.md): la anatomía de 10 pasos que sigue cada laboratorio.
- [labs/README.md](labs/README.md): los archivos de cada carpeta de laboratorio y la regla de las páginas de lección.
- [templates/](templates/): la plantilla de especificación petrolera ([versión en español](templates/oilfield-spec.es.md)).

Reglas en breve:

- Nunca nombres un producto de agente de programación en una lección. Los pasos específicos de cada producto van en [`agents/`](agents/README.es.md).
- Cada error sembrado lleva la etiqueta CODE, ENG, STAT o AI.
- Se escribe primero en inglés y luego se mantiene al día el espejo en español (`site/src/content/docs/es/`).
- Los visuales no llevan texto incrustado: los textos van en `i18n/en.json` e `i18n/es.json`.
- Antes de decir "listo", ejecuta y reporta:

  ```bash
  python scripts/check_labs.py
  cd site && npm test && npm run build
  node scripts/check_links.mjs
  ```

## Licencias

- **Código**: MIT ([LICENSE](LICENSE)).
- **Contenido de las lecciones** (texto, diseños de tarjetas visuales, quizzes, transcripciones de críticas): CC BY 4.0 ([LICENSE-CONTENT.md](LICENSE-CONTENT.md)).
- **Los datos** mantienen su propia licencia ([DATA_LICENSES.md](DATA_LICENSES.md)). Solo se pueden subir datos CC BY, CC0, NLOD o MIT (más archivos LAS del Kansas Geological Survey con su cita); nunca datos con términos no comerciales.

Al contribuir aceptas que tu aportación se publique bajo estas mismas licencias.
