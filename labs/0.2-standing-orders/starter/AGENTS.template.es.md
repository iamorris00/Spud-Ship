# AGENTS.md: órdenes permanentes de este proyecto

<!-- Plantilla del lab 0.2 de Spud & Ship. Cópiala a la raíz de tu proyecto como
     AGENTS.md, reemplaza cada ___ y borra lo que no aplique. Mantenla corta: el
     agente la lee completa al comenzar cada sesión. -->

## Qué es este proyecto

___ (una o dos líneas: la herramienta, quién la usa, qué pozo o campo).

## Datos

| Archivo | Qué es | Profundidad | Unidad | Referencia |
|---|---|---|---|---|
| `data/logs.json` | Registros a hueco abierto | MD | m | KB |
| `data/survey.parquet` | Survey direccional | MD, TVD | pies US survey | RKB |
| ___ | ___ | ___ | ___ | ___ |

## Convenciones de campo

- **Unidades:** guarda los resultados en SI (m, kPa, °C, m³). Conserva la unidad de origen en los metadatos. Convierte de forma explícita y escribe el factor en el código (pie US survey = 0.3048006096 m; pie internacional = 0.3048 m). Nunca conviertas en silencio.
- **Profundidad:** cada columna de profundidad dice si es MD o TVD y su referencia (KB, RKB, GL, MSL). Si dos entradas usan referencias distintas, dilo e indica la diferencia.
- **Nulos:** los valores nulos (`null`, -999.25, -9999) son datos faltantes. Nunca los grafiques, promedies, interpoles ni uses para entrenar.
- **Límites físicos:** ___ (p. ej. TVD ≤ MD; GR ≥ 0 gAPI; densidad 1.0–3.2 g/cm³).

## Los datos de entrada son de solo lectura

- Nunca modifiques, sobrescribas ni borres nada en `data/`. Escribe los resultados en `out/`.
- Si una tarea parece requerir cambiar un archivo de entrada, detente y pregunta.

## Cómo reportar

- Al comienzo de cada respuesta que toque profundidades, declara el tipo de profundidad, la unidad y la referencia de cada entrada y de la salida.
- Reporta cada comprobación con el comando que ejecutaste y su salida. No escribas "verificado", "probado" ni ✓ sin ellos.
- Si no pudiste comprobar algo, di "no comprobado".

## Control de versiones

- Antes de cambiar código, comprueba que el árbol de trabajo está limpio (`git status`). Si no lo está, detente y avísame.
- Un cambio, un commit, con un mensaje que diga qué cambió y por qué.
- El trabajo riesgoso o exploratorio va en su propia rama.
- Nunca reescribas la historia (`git push --force`, `git reset --hard` en ramas compartidas) ni cambies la configuración de git.

## Comprobaciones antes de decir "listo"

```bash
___   # p. ej. python -I scripts/check_tvd.py
```
