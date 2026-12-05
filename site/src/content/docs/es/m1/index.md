---
title: "Módulo 1 · Pre-spud"
description: "El plan del pozo"
sidebar:
  label: "Resumen"
  order: 0
---

**Etapa del pozo:** Pre-spud: el plan del pozo

**Paso del oficio:** Especificación: qué construir, restricciones, prueba de aceptación

**Disciplina:** Geología / geofísica

## Historia de campo

> "Interpreto 40 líneas sísmicas por semana. ¿Podría un modelo pre-marcar las facies para que yo solo corrija?"
>
> *Cita ilustrativa, no una entrevista real.*

## Lo que vas a construir

| Lab | Lo que construyes | Estado |
|---|---|---|
| [1.1 Tu plan de pozo es una especificación](1-1/) | La especificación del Asistente Digital de Pozo, escrita a partir de un brief al estilo de un programa de perforación (objetivo, entradas, restricciones, criterios de aceptación). | Listo |
| [1.2 Una CNN ve geología](1-2/) | Segmentación de facies en recortes sísmicos 2D, con un visor en el navegador. | Ola 3 |

## Criterio de aceptación de ingeniería

Un intérprete corrige menos marcas de las que haría desde cero, en líneas de un área que el modelo nunca vio.

*Tú fijas los valores reales en la especificación de cada lab y los justificas.*

## Errores plantados

El paso de crítica de cada lab los esconde. Encuéntralos; cada uno está etiquetado por tipo de corrección (CODE, ENG, STAT, AI).

- **1.1** `AI` Sin prueba de aceptación, el agente inventa su propio criterio de éxito
- **1.2** `STAT` Recortes de entrenamiento y prueba tomados de inlines adyacentes (fuga espacial)

## Conjuntos de datos

| Conjunto | Licencia | Uso |
|---|---|---|
| [Facies de Parihaka (espejo HF)](https://huggingface.co/datasets/SRaha23/parihaka-taranaki) | CC BY 4.0 (cita el [original en Mendeley](https://data.mendeley.com/datasets/gnvyh3msrj)) | Conjunto sísmico principal, 6 clases de facies |
| [Interpretación F3 Países Bajos](https://zenodo.org/record/1471548) | CC BY 4.0 | Recortes 2D pequeños para la CNN |
| [Synthoseis](https://github.com/sede-open/synthoseis) | MIT | Volúmenes sintéticos pequeños en un portátil |

## Tarjetas visuales

- **1.1** «Spec vs vibe»: el mismo prompt con y sin restricciones
- **1.2** Kernels deslizándose sobre sísmica (fork de CNN Explainer)

## Bajo el capó

Agrupamiento no supervisado de atributos (k-means/PCA); sondeo de un modelo fundacional sísmico. *Opcional, para la ruta de ciencia de datos.*
