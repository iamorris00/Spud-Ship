# Spec · Lab 2.1 · Kit de QC de LAS / LAS QC kit

> Plantilla de spec petrolera. **El criterio de aceptación de ingeniería va primero.**
> Oilfield spec template. **The engineering acceptance criterion comes first.**

| Campo / Field | ES | EN |
|---|---|---|
| **Criterio de aceptación** / Acceptance criterion | La herramienta de QC reproduce la lista de defectos revisada a mano (`starter/hand-checked-defects.md`) en cinco archivos y nunca modifica los datos que lee. | The QC tool reproduces the hand-checked list of defects (`starter/hand-checked-defects.md`) on five files and never modifies the data it reads. |
| Objetivo / Goal | Que el agente revise cualquier LAS llamando a herramientas probadas, guiado por una skill, en vez de escribir un parser nuevo cada vez. | The agent QCs any LAS file by calling tested tools, guided by a skill, instead of writing a new parser each time. |
| Usuario / User | Un petrofísico o ingeniero de perforación que recibe archivos LAS de varias compañías y debe saber si se pueden usar. | A petrophysicist or drilling engineer who receives LAS files from several companies and must know whether they can be used. |
| Entrada / Input | Cinco archivos LAS 2.0 en `qc5/`: dos de Kansas (uno truncado a propósito) y tres de Utah FORGE 16A(78)-32. | Five LAS 2.0 files in `qc5/`: two from Kansas (one deliberately truncated) and three from Utah FORGE 16A(78)-32. |
| Salida / Output | Por archivo: una tabla de hallazgos (severidad, curva, intervalo en m y en la unidad original, hallazgo, evidencia), o un error de lectura explícito. | Per file: a findings table (severity, curve, interval in m and in the source unit, finding, evidence), or an explicit parse error. |
| Referencia de profundidad / Depth reference | La que declare el encabezado (PDAT, LMF, DMF). Si no la declara, el hallazgo es "referencia desconocida"; nunca suponer KB. | Whatever the header declares (PDAT, LMF, DMF). If it declares none, the finding is "reference unknown"; never assume KB. |
| Unidades / Units | Profundidad convertida a metros de forma explícita (1 ft = 0.3048 m), conservando la unidad original. Una curva sin unidad es un hallazgo. | Depth converted to metres explicitly (1 ft = 0.3048 m), keeping the source unit. A curve with no unit is a finding. |
| Nulos / Nulls | Cada tramo nulo se reporta como intervalo. Nunca se interpola, rellena ni promedia a través de él. | Every null run is reported as an interval. Never interpolated, filled or averaged across. |
| Límites físicos / Physical limits | GR 0–1000 gAPI; resistividad > 0; densidad 1.0–3.2 g/cm³; sónico 40–240 us/ft. Saturación (p. ej. TBIT10 en 1950 ohm.m) y curvas planas son hallazgos. | GR 0–1000 gAPI; resistivity > 0; density 1.0–3.2 g/cm³; sonic 40–240 us/ft. Saturation (e.g. TBIT10 at 1950 ohm.m) and flatlines are findings. |
| Errores / Errors | Un archivo que no se puede leer se reporta como error con el mensaje original. Nunca como "limpio". | A file that cannot be read is reported as an error with the original message. Never as "clean". |
| Fuera de alcance / Out of scope | Corregir, empalmar, ajustar en profundidad o remuestrear. La herramienta **solo lee**. | Fixing, splicing, depth-matching or resampling. The tool **only reads**. |
| Prueba de aceptación / Acceptance test | Checksum de los cinco archivos; sesión nueva: "Revisa todos los LAS de qc5/"; comparar fila por fila con la hoja; checksum otra vez, sin cambios. | Checksum the five files; fresh session: "QC every LAS file in qc5/"; compare row by row with the worksheet; checksum again, unchanged. |
