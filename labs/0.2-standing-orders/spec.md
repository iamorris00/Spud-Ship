# Spec · Lab 0.2 · Órdenes permanentes / Standing orders

> Plantilla de spec petrolera. **El criterio de aceptación de ingeniería va primero.**
> Oilfield spec template. **The engineering acceptance criterion comes first.**

| Campo / Field | ES | EN |
|---|---|---|
| **Criterio de aceptación** / Acceptance criterion | En una tarea nueva, el agente declara la referencia de profundidad y las unidades que usó sin que se lo pidan, y cada cambio que hace se puede deshacer con un solo comando de Git. | On a new task, the agent states the depth reference and units it used without being asked, and every change it makes can be undone with one Git command. |
| Objetivo / Goal | Un `AGENTS.md` en la raíz del proyecto que el agente lee en cada sesión, y un repositorio Git donde cada cambio del agente queda en su propio commit. | An `AGENTS.md` at the project root that the agent reads every session, and a Git repository where each agent change lands in its own commit. |
| Usuario / User | Un ingeniero que trabaja con un agente varios días seguidos y no quiere repetir las mismas reglas en cada prompt. | An engineer who works with an agent over several days and does not want to repeat the same rules in every prompt. |
| Entrada / Input | `data/logs.json` (registros de Utah FORGE 16A(78)-32, profundidad en **m**, MD desde **KB**) y `data/survey.parquet` (survey direccional, profundidad en **pies US survey**, MD y TVD desde **RKB**). Ver `starter/README.md`. | `data/logs.json` (Utah FORGE 16A(78)-32 logs, depth in **m**, MD from **KB**) and `data/survey.parquet` (directional survey, depth in **US survey feet**, MD and TVD from **RKB**). See `starter/README.md`. |
| Referencia de profundidad / Depth reference | Cada columna de profundidad nombra su referencia (KB, RKB, GL, MSL) y si es MD o TVD. Si dos archivos usan referencias distintas, el agente lo dice. | Every depth column names its reference (KB, RKB, GL, MSL) and whether it is MD or TVD. If two files use different references, the agent says so. |
| Unidades / Units | SI al guardar (m). La unidad de origen queda en los metadatos. Toda conversión es explícita, con su factor escrito. | SI in storage (m). The source unit stays in metadata. Every conversion is explicit, with its factor written down. |
| Nulos / Nulls | Los nulos (`null`, -999.25) son nulos: nunca se grafican, promedian ni interpolan como datos. | Nulls (`null`, -999.25) stay null: never plotted, averaged or interpolated as data. |
| Datos de entrada / Input data | `data/` es de solo lectura. Los resultados van a `out/`. | `data/` is read-only. Results go to `out/`. |
| Evidencia / Evidence | Cada "verificado" lleva el comando que se ejecutó y su salida. | Every "verified" comes with the command that was run and its output. |
| Fuera de alcance / Out of scope | Calcular la trayectoria completa (mínima curvatura), corregir el datum entre KB y RKB. | Computing the full trajectory (minimum curvature), correcting the datum between KB and RKB. |
| Prueba de aceptación / Acceptance test | En una sesión nueva, pedir "agrega TVD a los registros". La respuesta nombra MD/TVD, m/pies y KB/RKB sin que se pregunte, `data/` queda intacto (`git status` limpio en `data/`), y `git revert <commit>` deshace el cambio. | In a fresh session, ask "add TVD to the logs". The reply names MD/TVD, m/ft and KB/RKB without being asked, `data/` is untouched (`git status` clean under `data/`), and `git revert <commit>` undoes the change. |
