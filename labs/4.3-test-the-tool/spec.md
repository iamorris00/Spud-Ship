# Spec · Lab 4.3 · Pruebas del QC / QC tests

> Plantilla de spec petrolera. **El criterio de aceptación de ingeniería va primero.**
> Oilfield spec template. **The engineering acceptance criterion comes first.**

| Campo / Field | ES | EN |
|---|---|---|
| **Criterio de aceptación** / Acceptance criterion | Cada prueba falla con al menos un defecto sembrado, y la batería se ejecuta en cada push. | Every test fails on at least one planted defect, and the suite runs on every push. |
| Objetivo / Goal | Una batería de pruebas que convierte cada regla del QC en una comprobación que puede fallar. | A test suite that turns every QC rule into a check that can fail. |
| Usuario / User | El petrofísico que confía en el QC del Asistente antes de interpretar un pozo, y quien cambie el código después. | The petrophysicist who relies on the Assistant's QC before interpreting a well, and whoever changes the code next. |
| Bajo prueba / Under test | `read_las(path)` y `run_qc(log)` del Asistente (lab 2.1). | The Assistant's `read_las(path)` and `run_qc(log)` (lab 2.1). |
| Entrada / Input | `tests/fixtures/well.las` (KGS, Prouse 'L' 1-35) y copias con un defecto hechas por `plant_defect.py`. | `tests/fixtures/well.las` (KGS, Prouse 'L' 1-35) and one-defect copies made by `plant_defect.py`. |
| Referencia de profundidad / Depth reference | El archivo dice `PDAT UNK`: el lector debe dar "unknown" y el QC reportarlo. Nunca suponer KB. | The file says `PDAT UNK`: the reader must give "unknown" and QC must report it. Never assume KB. |
| Unidades / Units | Profundidad guardada en m, con la unidad de origen (FT) conservada. Curva sin unidad (GR) → `None` y hallazgo de QC; nunca inventar "gAPI". | Depth stored in m, source unit (FT) kept. Curve with no unit (GR) → `None` and a QC finding; never invent "gAPI". |
| Nulos / Nulls | -999.25 → NaN al leer. Las pruebas comparan con `equal_nan=True`. | -999.25 → NaN on read. Tests compare with `equal_nan=True`. |
| Límites físicos / Physical limits | GR ≥ 0 en cualquier unidad. Límites superiores solo cuando la unidad es conocida; 150 gAPI es una escala de pista, no un límite físico. | GR ≥ 0 in any unit. Upper limits only when the unit is known; 150 gAPI is a track scale, not a physical limit. |
| Solo lectura / Read only | Ni el archivo en disco ni el registro en memoria cambian al leer o hacer QC. | Neither the file on disk nor the log in memory changes on read or QC. |
| Fuera de alcance / Out of scope | Modelos y división por pozo (ola 2). Pruebas que fijan la salida actual del código (snapshots) sin revisión humana. | Models and by-well splits (wave 2). Tests that freeze the code's current output (snapshots) without human review. |
| Prueba de aceptación / Acceptance test | Para cada prueba: sembrar su defecto → rojo; quitarlo → verde. El workflow de CI aparece en cada push. | For each test: plant its defect → red; remove it → green. The CI workflow shows up on every push. |
