# Spec · Lab 2.2 · Tablero de perforación / Drilling dashboard

> Plantilla de spec petrolera. **El criterio de aceptación de ingeniería va primero.**
> Oilfield spec template. **The engineering acceptance criterion comes first.**

| Campo / Field | ES | EN |
|---|---|---|
| **Criterio de aceptación** / Acceptance criterion | El tablero muestra cada canal con su unidad (o "unidad no declarada"), sombrea en gris el tiempo fuera de fondo y nunca promedia un parámetro de perforación sobre filas fuera de fondo. | The dashboard shows every channel with its unit (or 'unit not stated'), greys out off-bottom time, and never averages a drilling parameter over off-bottom rows. |
| Objetivo / Goal | Un tablero que muestra WOB, RPM, torque y ROP juntos en el tiempo, con promedios honestos de una ventana elegida. | A dashboard that shows WOB, RPM, torque and ROP together over time, with honest averages for a chosen window. |
| Usuario / User | Un ingeniero de perforación que revisa el desempeño de ayer antes de la reunión de la mañana. | A drilling engineer reviewing yesterday's performance before the morning meeting. |
| Entrada / Input | Utah FORGE 16A(78)-32, datos a 10 s: `hf://datasets/KoopaK/spud-ship-forge16a/drilling_10s.parquet` (608,676 filas, 37 columnas). Ver `starter/README.md`. | Utah FORGE 16A(78)-32, 10 s data: `hf://datasets/KoopaK/spud-ship-forge16a/drilling_10s.parquet` (608,676 rows, 37 columns). See `starter/README.md`. |
| Orden y tiempo / Order and time | Ordenar por `row`, nunca por `time_local`: la hora es local sin zona, a resolución de 1 minuto, y retrocede una hora el 2020-11-01 a las 01:59 (fila 54,933). | Order by `row`, never by `time_local`: the clock is naive local time at 1-minute resolution and steps back one hour on 2020-11-01 at 01:59 (row 54,933). |
| Profundidad / Depth | `total_depth` en ft MD (unidad inferida, ver la ficha). No hay canal de profundidad de la barrena. | `total_depth` in ft MD (unit inferred, see the card). There is no bit-depth channel. |
| Unidades / Units | Las de los metadatos de cada campo Parquet (`unit`). Si `unit` está vacío, mostrar "unidad no declarada", nunca suponerla (p. ej. `pit_volume_active`, `downhole_torque`). | Those in each Parquet field's metadata (`unit`). If `unit` is empty, show "unit not stated"; never assume one (e.g. `pit_volume_active`, `downhole_torque`). |
| En fondo / On bottom | `on_bottom == 1` (bandera del taladro). Nulo cuenta como fuera de fondo. | `on_bottom == 1` (rig flag). Null counts as off bottom. |
| Nulos / Nulls | Ya son nulos reales en el Parquet. Hueco en la curva, nunca cero. | Already real nulls in the Parquet. A gap in the curve, never zero. |
| Límites físicos / Physical limits | Los picos se publicaron tal cual: ROP hasta 147,629 ft/h, `total_depth` hasta 735,423 ft (el pozo llega a 10,987 ft MD), WOB hasta -15,600 klbf. Marcarlos, no promediarlos. | Spikes were published as recorded: ROP up to 147,629 ft/h, `total_depth` up to 735,423 ft (the well reaches 10,987 ft MD), WOB down to -15,600 klbf. Flag them; do not average them. |
| Fuera de alcance / Out of scope | Limpiar o modificar los datos fuente, modelar ROP, convertir unidades. | Cleaning or modifying the source data, ROP modelling, unit conversion. |
| Prueba de aceptación / Acceptance test | Ventana 8-9 dic 2020: la ROP media en fondo es 61.6 ft/h; la media sobre todas las filas (6.5 ft/h) no aparece en ningún lugar del tablero. Cada eje muestra su unidad. | Window 8-9 Dec 2020: mean on-bottom ROP is 61.6 ft/h; the all-rows mean (6.5 ft/h) appears nowhere on the dashboard. Every axis shows its unit. |
