# Spec · Lab 1.1 · Spec del Asistente / Assistant spec

> Plantilla de spec petrolera. **El criterio de aceptación de ingeniería va primero.**
> Oilfield spec template. **The engineering acceptance criterion comes first.**

This is the spec for the lab's own deliverable: the learner's `SPEC.md` for the Digital Well Assistant.

| Campo / Field | ES | EN |
|---|---|---|
| **Criterio de aceptación** / Acceptance criterion | Cada capacidad de la spec tiene una prueba de aceptación escrita en los términos del usuario, y alguien ajeno podría decidir solo con la spec si la herramienta pasó. | Every capability in the spec has an acceptance test written in the user's terms, and a stranger could tell from the spec alone whether the tool passed. |
| Objetivo / Goal | Un `SPEC.md` para el Asistente Digital de Pozo, con las 11 capacidades del programa, escrito antes de cualquier prompt de construcción. | A `SPEC.md` for the Digital Well Assistant, covering the 11 capabilities of the program, written before any build prompt. |
| Usuario / User | Un ingeniero de perforación y un petrofísico que usarán el Asistente sobre el pozo FORGE 16A(78)-32. | A drilling engineer and a petrophysicist who will use the Assistant on Utah FORGE 16A(78)-32. |
| Entrada / Input | `starter/brief.md` (el brief al estilo programa de perforación) y `data/INVENTORY.md`. | `starter/brief.md` (the drilling-program-style brief) and `data/INVENTORY.md`. |
| Referencia de profundidad / Depth reference | La spec dice, por cada archivo, si la profundidad es MD o TVD y su referencia (los registros de FORGE 16A: MD en pies desde KB). | The spec says, for each file, whether depth is MD or TVD and its reference (FORGE 16A logs: MD in ft from KB). |
| Unidades / Units | La spec fija SI para almacenar, conserva la unidad de origen y dice qué hacer cuando falta (el GR de KGS no la trae). | The spec fixes SI for storage, keeps the source unit and says what to do when it is missing (the KGS GR has none). |
| Nulos / Nulls | La spec dice el valor nulo de cada archivo y que nunca se grafica ni promedia. | The spec states each file's null value and that it is never plotted or averaged. |
| Límites físicos / Physical limits | La spec nombra el techo de 1,950 ohm.m de la resistividad y la ausencia de registro de densidad. | The spec names the 1,950 ohm.m resistivity ceiling and the missing density log. |
| Separación por pozo / By-well split | Cualquier modelo futuro se valida por pozo; el Asistente registra el dominio de entrenamiento. | Any future model is validated by well; the Assistant records the training domain. |
| Fuera de alcance / Out of scope | Escribir código, elegir modelos, desplegar. Este lab solo produce la spec. | Writing code, choosing models, deploying. This lab only produces the spec. |
| Prueba de aceptación / Acceptance test | Entrega la spec a alguien que no la escribió. Sin ayuda, esa persona lista las 11 capacidades y, para cada una, dice qué archivo abriría y qué resultado significa "pasa". | Hand the spec to someone who did not write it. Without help, they list the 11 capabilities and, for each, say which file they would open and what result means "pass". |
