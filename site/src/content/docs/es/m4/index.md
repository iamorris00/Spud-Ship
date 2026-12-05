---
title: "Módulo 4 · Completamiento y evaluación de formaciones"
description: "Prueba y valida"
sidebar:
  label: "Resumen"
  order: 0
---

**Etapa del pozo:** Completamiento y evaluación de formaciones

**Paso del oficio:** Prueba y validación: ¿lo que construimos está bien?

**Disciplina:** Petrofísica / geología

## Historia de campo

> "El agente construyó un predictor de litología con 95% de exactitud. ¿Debería confiar en él?"
>
> *Cita ilustrativa, no una entrevista real.*

## Lo que vas a construir

| Lab | Lo que construyes | Estado |
|---|---|---|
| [4.1 Litología desde registros, y por qué dijo lutita](4-1/) | Árboles → random forest → gradient boosting sobre FORCE 2020, con SHAP por profundidad. | Ola 2 |
| [4.2 Predice un registro faltante](4-2/) | Regresión para sónico/densidad con validación honesta, barras de error y una verificación de aplicabilidad. | Ola 2 |
| [4.3 Prueba la herramienta del agente](4-3/) | Pruebas de límites físicos, división por pozo y unidades en CI; luego un agente revisor que no vio la construcción. | Listo |

## Criterio de aceptación de ingeniería

En pozos que el modelo nunca vio, el error es menor que la diferencia que cambiaría la decisión petrofísica, y ninguna predicción sale de los límites físicos.

*Tú fijas los valores reales en la especificación de cada lab y los justificas.*

## Errores plantados

El paso de crítica de cada lab los esconde. Encuéntralos; cada uno está etiquetado por tipo de corrección (CODE, ENG, STAT, AI).

- **4.1** `STAT` 95% de exactitud en un conjunto dominado por lutita; la profundidad es la variable principal
- **4.2** `ENG` Valores de sónico fuera de los límites físicos
- **4.2** `STAT` Validado sobre el pozo de entrenamiento
- **4.3** `CODE` Pruebas que verifican la propia salida del código

## Conjuntos de datos

| Conjunto | Licencia | Uso |
|---|---|---|
| [Litología FORCE 2020](https://zenodo.org/records/4351156) | CC BY 4.0 | Conjunto petrofísico principal (118 pozos) |
| Registros FORGE 16A(78)-32 ([GDR 1292](https://gdr.openei.org/submissions/1292); espejo [spud-ship-forge16a](https://huggingface.co/datasets/KoopaK/spud-ship-forge16a)) | CC BY 4.0 | El pozo del Asistente: sirve para practicar la verificación de aplicabilidad (un pozo en granito está fuera del dominio de entrenamiento del Mar del Norte) |
| [Litología en imágenes de núcleo (Mendeley)](https://data.mendeley.com/datasets/b6rj29mrss) | CC BY 4.0 | CNN sobre fotos de núcleo (solo bajo el capó) |

## Tarjetas visuales

- **4.1** Árbol que se divide en GR al mover los deslizadores; barras SHAP junto a las pistas del registro
- **4.2** Superposición de pista predicha vs real con banda de incertidumbre
- **4.3** Lista «Pruebas como criterios de aceptación» que se va iluminando

## Bajo el capó

Porosidad/saturación bayesiana con P10/P50/P90 (PyMC); CNN sobre fotos de núcleo. *Opcional, para la ruta de ciencia de datos.*
