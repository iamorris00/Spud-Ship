# Model card: Asistente Spud & Ship, QC de LAS (`qc.py`)

*Ejemplo lleno del lab 7.2 (versión en español; la de referencia es `MODEL_CARD_qc.md`). Commit: `7b3285899efbe52a84c1c046ee621e18a9ef8b60`.*

## 1. Qué es
Componente `assistant/src/spudship_assistant/qc.py`, función `run_qc(log)`. Versión 0.1.0. **Basado en reglas: no hay modelo entrenado ni datos de entrenamiento.** Cada decisión es un umbral en una constante con nombre. Solo lectura.

## 2. Uso previsto
Señalar problemas de datos en un LAS 2.0 o 3.0 antes de interpretarlo. Fuera de alcance: interpretación, corregir datos, decidir que un archivo es "bueno". Un archivo sin hallazgos solo pasó estas revisiones.

## 3. Con qué se probó (y nada más)
Comando: `cd assistant && uv run pytest -q tests/test_qc_fixtures.py`. **2 pozos reales** (Prouse L 1-35 de Kansas, sha256 `940b3134`, 6 hallazgos esperados; Utah FORGE 16A(78)-32 corrida 8, `65d81e34`, 16) y **3 archivos sintéticos** (4, 4 y 2). No es una tasa de detección: 10 defectos plantados son muy pocos para dar un recall.

**No probado en:** pozos FORCE 2020 del Mar del Norte, Volve, LAS 1.2, LAS con líneas envueltas, pozos fuera de Kansas y Utah.

## 4. Límites conocidos, con números
- **Los picos pequeños no se reportan.** `SPIKE_K = 30` sigmas robustas locales. Picos de una muestra en la GR de Prouse, en 5 profundidades: +100 gAPI 0/5, +200 gAPI 2/5, +400 gAPI 4/5, +800 gAPI 5/5 (`starter/examples/spike_probe.py`).
- Excursiones de más de 2 muestras no son picos (`SPIKE_MAX_WIDTH = 2`).
- Con la unidad en blanco no se revisan límites físicos (GR de Prouse): sale `missing_unit`.
- Líneas planas de menos de 10 muestras no se reportan (`FLAT_MIN_RUN = 10`).
- Nulos: solo el valor NULL del encabezado.
- La referencia de profundidad y MD/TVD nunca se infieren: si el encabezado no lo dice, se reporta "no declarado".

## 5. Cómo verificarlo
`cd assistant && uv run pytest -q` y `uv run python -m spudship_assistant.report ../data/samples/kgs/1032645681.las --out out`. La procedencia del informe da sha256, commit, comando y umbrales.

## 6. Cuándo dejar de usarla
Si los hallazgos de un fixture cambian sin cambiar el archivo esperado; si se necesita en un tipo de pozo "no probado" y no hay tiempo de agregar un fixture revisado a mano; si no hay responsable (ver `DECOMMISSION_PLAN.es.md`).
