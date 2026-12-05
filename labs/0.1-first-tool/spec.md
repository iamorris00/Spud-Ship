# Spec · Lab 0.1 · Visor LAS / LAS viewer

> Plantilla de spec petrolera. **El criterio de aceptación de ingeniería va primero.**
> Oilfield spec template. **The engineering acceptance criterion comes first.**

| Campo / Field | ES | EN |
|---|---|---|
| **Criterio de aceptación** / Acceptance criterion | Cada curva se muestra con su unidad y su referencia de profundidad, y los nulos nunca se dibujan. | Every curve is shown with its unit and depth reference, and nulls are never drawn. |
| Objetivo / Goal | Una página web que muestra un archivo LAS como pistas de registro. | A web page that shows a LAS file as log tracks. |
| Usuario / User | Un petrofísico que revisa un pozo antes de una reunión. | A petrophysicist checking a well before a meeting. |
| Entrada / Input | Un archivo LAS 2.0, copiado a `data/well.las` (ver `starter/README.md`). | One LAS 2.0 file, copied to `data/well.las` (see `starter/README.md`). |
| Referencia de profundidad / Depth reference | La que declare el encabezado (KB, GL…). Si no la declara, mostrar "desconocida", nunca inventarla. | Whatever the header declares (KB, GL…). If it declares none, show "unknown"; never invent one. |
| Unidades / Units | Las del encabezado `~Curve`, visibles en cada pista. Si el encabezado no trae unidad (el GR del archivo de ejemplo no la trae), mostrar "sin unidad", nunca suponerla. | Those in the `~Curve` header, visible on every track. If the header has no unit (the sample file's GR has none), show "no unit"; never assume one. |
| Nulos / Nulls | El valor de `NULL` del encabezado (p. ej. -999.25) se convierte en vacío: hueco en la curva. | The header `NULL` value (e.g. -999.25) becomes empty: a gap in the curve. |
| Límites físicos / Physical limits | GR ≥ 0 gAPI; resistividad > 0 (escala logarítmica). | GR ≥ 0 gAPI; resistivity > 0 (log scale). |
| Fuera de alcance / Out of scope | Editar datos, interpretar, exportar. La herramienta **solo lee**. | Editing data, interpretation, export. The tool **only reads**. |
| Prueba de aceptación / Acceptance test | Abrir el archivo de ejemplo: la profundidad crece hacia abajo, cada pista muestra su unidad, y en los intervalos nulos la curva se corta. | Open the sample file: depth increases downward, every track shows its unit, and the curve breaks over null intervals. |
