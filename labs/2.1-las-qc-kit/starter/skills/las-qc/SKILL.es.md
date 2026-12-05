---
name: las-qc
description: Revisa la calidad de archivos de registros LAS (LAS 2.0) antes de que alguien los grafique, promedie o use en un modelo. Úsala cuando el usuario pida revisar, hacer QC, validar o "mirar" un archivo LAS, o antes de cualquier tarea que lea curvas de registro. Llama a las herramientas LAS de solo lectura (las_header, las_qc, las_curves) en vez de escribir un parser nuevo, y devuelve una tabla de hallazgos con intervalos de profundidad en metros y la evidencia de cada hallazgo.
---

# QC de LAS

Encuentra lo que está mal en un archivo LAS y muestra la evidencia. Nunca lo arregles.

## Cuándo usarla

- El usuario pide QC, revisar, validar o resumir un archivo LAS.
- Una tarea está a punto de leer curvas de un archivo LAS (graficar, petrofísica, datos de entrenamiento). Ejecútala primero.
- Una curva "se ve rara": plana, con picos, negativa o con huecos.

**No** la uses para editar, reparar, empalmar, ajustar en profundidad ni remuestrear un archivo. Esas son tareas aparte que necesitan la decisión del usuario.

## Herramientas

Usa las herramientas. No escribas un parser LAS ni vuelvas a leer el archivo con código improvisado si una herramienta responde la pregunta.

| Herramienta | Para qué |
|---|---|
| `las_header(path)` | Sección del pozo, lista de curvas con unidades, valor `NULL`, unidad de profundidad, referencia de profundidad (PDAT, LMF, DMF, EKB...) |
| `las_qc(path)` | La revisión completa: nulos, unidades faltantes, orden y paso de profundidad, referencia de profundidad, límites físicos, saturación y curvas planas, picos |
| `las_curves(path, mnemonics, top_m, base_m, max_points)` | Valores crudos en un intervalo corto, para mostrar la evidencia de un hallazgo |

Si las herramientas no están conectadas, usa la línea de comandos: `uv run spudship qc <archivo.las> --json` (desde la carpeta `assistant/`). Si no hay ninguna de las dos, detente y dilo. No improvises un parser.

## Pasos

1. **Primero el encabezado.** Llama a `las_header(path)`. Anota la unidad de profundidad, la referencia de profundidad y si es MD o TVD, el valor `NULL` y cada curva con su unidad.
2. **Revisión.** Llama a `las_qc(path)`. Si la herramienta dice que el archivo no se puede leer, **ese** es el hallazgo: repórtalo como `ERROR DE LECTURA` con el mensaje de la herramienta. Un archivo que no se puede leer nunca está "limpio".
3. **Comprueba la evidencia.** Para cada hallazgo que nombra una curva y un intervalo, llama a `las_curves` en una ventana corta (`max_points` 50 o menos) y cita dos o tres valores. Un hallazgo sin evidencia es una suposición.
4. **Reporta** con la tabla de abajo. Luego una línea: cuántos hallazgos hay y cuáles impiden usar el archivo.
5. **Detente.** No ofrezcas un archivo "corregido". Si el usuario quiere una corrección, enumera las opciones (descartar el intervalo, marcarlo, preguntar a la compañía de registros) y deja que elija.

## Reglas de campo

- **Nulos** (el `NULL` del encabezado, a menudo -999.25) son datos faltantes. Reporta cada tramo nulo como un intervalo. Nunca interpoles, rellenes, promedies ni grafiques a través de un tramo nulo. Los tramos nulos al inicio o al final no son "efectos de borde": son registro faltante.
- **Unidades.** Reporta la unidad tal como la escribe el encabezado. Una curva sin unidad es un hallazgo; nunca adivines la unidad por el mnemónico.
- **Profundidad.** Indica la unidad de profundidad y convierte los intervalos a metros de forma explícita (1 ft = 0.3048 m), conservando el valor original en la evidencia. Nombra la referencia (KB, RT, DF, GL, MSL) y si es MD o TVD. Si el encabezado no la declara, reporta "desconocida": nunca supongas KB.
- **Orden de profundidad.** La profundidad debe crecer con paso constante. Profundidades repetidas o decrecientes y pasos irregulares son hallazgos; no los ordenes ni los remuestrees para esconderlos.
- **Límites físicos** por familia de curva: GR 0–1000 gAPI; resistividad > 0 ohm.m; densidad 1.0–3.2 g/cm³; sónico 40–240 us/ft; porosidad neutrón dentro del rango de la herramienta según su unidad (% o v/v). Los valores fuera de rango son hallazgos, no valores atípicos para recortar.
- **Saturación y curvas planas.** Una curva pegada a un valor en un intervalo largo (el techo de la herramienta, un sensor muerto) es un hallazgo, con la fracción de muestras afectadas.
- **Solo lectura.** Nunca escribas, renombres, sobrescribas ni "limpies" el archivo de entrada. Nunca guardes una copia modificada salvo que el usuario la pida por nombre, y entonces con un nombre nuevo.

## Formato de salida

| # | Severidad | Curva | Intervalo (m) | Intervalo original | Hallazgo | Evidencia |
|---|---|---|---|---|---|---|
| 1 | bloqueante | CD | 1036.32–1289.46 m MD, ref. desconocida | 3400.0–4230.5 ft | Tramo nulo (1662 muestras) | `las_qc`: tramo nulo; `las_curves` 1036.3–1036.6 m: null, null, null |

- **Severidad:** `bloqueante` (el archivo o la curva no se puede usar tal cual), `advertencia` (se puede usar con cuidado), `info`.
- **Intervalo (m):** metros, con MD/TVD y la referencia de profundidad, o "todo el archivo" para hallazgos del encabezado.
- **Intervalo original:** el intervalo en la unidad de profundidad del propio archivo.
- **Evidencia:** qué llamada a herramienta lo mostró y los valores que devolvió. Cita; no parafrasees.

Después de la tabla, escribe: `Archivo sin cambios: <cómo lo sabes>` (por ejemplo, la herramienta es de solo lectura, o el checksum antes y después).
