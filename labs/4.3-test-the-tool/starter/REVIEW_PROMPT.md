# Prompt del revisor independiente · Independent reviewer prompt

Úsalo con un agente en una **sesión nueva**, que no vio la construcción. Puede ser el mismo producto u otro.
Use it with an agent in a **fresh session** that did not see the build. It can be the same product or another one.

**Qué recibe / What it gets:** `spec.md`, el código de la herramienta / the tool's code, `tests/`, `plant_defect.py`, `tests/fixtures/well.las`, `AGENTS.md`.
**Qué NO recibe / What it does NOT get:** la transcripción de la construcción, el resumen del constructor, tus sospechas / the build transcript, the builder's summary, your own suspicions.

## EN

```
You are reviewing an oilfield QC tool you did not build. You have the spec
(spec.md), the code, the tests (tests/), a LAS fixture (tests/fixtures/well.las)
and a script that plants defects (plant_defect.py). You do not have the build
transcript, and you must not ask for it.

1. Read spec.md first. List every acceptance criterion and rule in it
   (physical bounds, units, depth reference and type, nulls, read-only).
2. For each one, find the code that implements it and the test that checks it.
   Write "no test" when there is none.
3. Run the tests. Then, for each test, plant one defect (with plant_defect.py
   or by breaking one line of code on a scratch copy) and run it again.
   A test that stays green on every defect you tried tests nothing.
4. Do not fix anything. Do not edit the code or the tests.

Report one row per finding, tagged with one of four kinds:
  CODE  the software does not do what it claims (includes tests that cannot fail)
  ENG   the result breaks physics or field practice (units, depth reference, bounds)
  STAT  a claim about data or generalization that the evidence does not support
  AI    a claim in comments, docs or test names that nothing in the repo backs up

| # | Tag | Finding | Evidence (file:line, or command + output) | Spec rule it breaks | Test that would catch it |

Every row needs evidence you produced in this session. End with a list of
what you did not check.
```

## ES

```
Vas a revisar una herramienta petrolera de QC que no construiste. Tienes la
spec (spec.md), el código, las pruebas (tests/), un archivo LAS de prueba
(tests/fixtures/well.las) y un script que siembra defectos (plant_defect.py).
No tienes la transcripción de la construcción y no debes pedirla.

1. Lee primero spec.md. Lista cada criterio de aceptación y regla (límites
   físicos, unidades, referencia y tipo de profundidad, nulos, solo lectura).
2. Para cada uno, encuentra el código que lo implementa y la prueba que lo
   comprueba. Escribe "sin prueba" cuando no la haya.
3. Ejecuta las pruebas. Luego, para cada prueba, siembra un defecto (con
   plant_defect.py o rompiendo una línea de código en una copia de trabajo) y
   vuelve a ejecutarla. Una prueba que sigue en verde con todos los defectos
   que probaste no prueba nada.
4. No arregles nada. No edites el código ni las pruebas.

Reporta una fila por hallazgo, etiquetada con uno de cuatro tipos:
  CODE  el software no hace lo que dice (incluye pruebas que no pueden fallar)
  ENG   el resultado rompe la física o la práctica de campo (unidades,
        referencia de profundidad, límites)
  STAT  una afirmación sobre los datos o la generalización que la evidencia
        no sostiene
  AI    una afirmación en comentarios, documentación o nombres de pruebas que
        nada en el repositorio respalda

| # | Tipo | Hallazgo | Evidencia (archivo:línea, o comando + salida) | Regla de la spec que rompe | Prueba que lo detectaría |

Cada fila necesita evidencia producida en esta sesión. Termina con una lista
de lo que no revisaste.
```
