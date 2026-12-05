---
title: "Módulo 0 · Inducción"
description: "Prepara tu cuadrilla de IA"
sidebar:
  label: "Resumen"
  order: 0
---

**Etapa del pozo:** Inducción

**Paso del oficio:** Configuración: agente, AGENTS.md, Git, primera herramienta

**Disciplina:** Todas

## Historia de campo

> "Instalé la herramienta de IA y me reescribió todo el notebook. ¿Cómo hago que trabaje *conmigo*?"
>
> *Cita ilustrativa, no una entrevista real.*

## Lo que vas a construir

| Lab | Lo que construyes | Estado |
|---|---|---|
| [0.1 Primera herramienta en 30 minutos](0-1/) | Configura un agente y crea con vibe coding una página web que visualiza archivos LAS. | Listo |
| [0.2 Órdenes permanentes y el reporte diario](0-2/) | Un AGENTS.md con convenciones de campo (unidades, referencia de profundidad, nulos); commit, rama y revertir lo que el agente rompió. | Listo |

## Criterio de aceptación de ingeniería

Cada curva se muestra con su unidad y su referencia de profundidad, y los nulos nunca se dibujan.

*Tú fijas los valores reales en la especificación de cada lab y los justificas.*

## Errores plantados

El paso de crítica de cada lab los esconde. Encuéntralos; cada uno está etiquetado por tipo de corrección (CODE, ENG, STAT, AI).

- **0.1** `ENG` Valor nulo -999.25 graficado como dato real
- **0.2** `ENG` Pies y metros mezclados entre dos curvas
- **0.2** `AI` El agente reporta «unidades verificadas» sin ninguna verificación en la transcripción

## Conjuntos de datos

| Conjunto | Licencia | Uso |
|---|---|---|
| [Archivo LAS del KGS](https://www.kgs.ku.edu/PRS/Scans/Log_Summary/) | Uso y redistribución libres con cita | Gran corpus LAS; los archivos se leen de los ZIP anuales (las URL por archivo están caídas) |

## Tarjetas visuales

- **0.1** «Bucle del agente»: leer, planear, actuar, verificar, sobre un IDE simulado
- **0.2** Antes/después: la misma tarea con y sin AGENTS.md

## Bajo el capó

Hooks, subagentes y orquestación (la capa avanzada; backlog de la v2). *Opcional, para la ruta de ciencia de datos.*
