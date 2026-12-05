---
title: "Módulo 2 · Spud"
description: "Equípate y abre el primer hoyo"
sidebar:
  label: "Resumen"
  order: 0
---

**Etapa del pozo:** Spud

**Paso del oficio:** Herramientas: skills, MCP, primera construcción con datos reales

**Disciplina:** Petrofísica, perforación

## Historia de campo

> "Cada vez que le pido al agente que lea un archivo LAS escribe un parser nuevo, y cada uno falla de una manera distinta."
>
> *Cita ilustrativa, no una entrevista real.*

## Lo que vas a construir

| Lab | Lo que construyes | Estado |
|---|---|---|
| [2.1 Skills y herramientas: el kit de QC de LAS](2-1/) | Conecta un servidor MCP que lee LAS y escribe una skill de «QC de LAS»; la herramienta marca picos, nulos y desfases de profundidad. | Listo |
| [2.2 Lee el pulso del taladro](2-2/) | Carga datos de perforación a 1 segundo y arma un tablero de perforación multicanal. | Ola 2 |

## Criterio de aceptación de ingeniería

La herramienta de QC reproduce una lista de defectos revisada a mano en cinco archivos y nunca modifica los datos que lee.

*Tú fijas los valores reales en la especificación de cada lab y los justificas.*

## Errores plantados

El paso de crítica de cada lab los esconde. Encuéntralos; cada uno está etiquetado por tipo de corrección (CODE, ENG, STAT, AI).

- **2.1** `CODE` Errores de lectura tragados y el archivo reportado como limpio
- **2.1** `ENG` Una «corrección» de desfase de profundidad que interpola a través de vacíos
- **2.2** `ENG` ROP promediada mientras la broca está despegada del fondo

## Conjuntos de datos

| Conjunto | Licencia | Uso |
|---|---|---|
| [Archivo LAS del KGS](https://www.kgs.ku.edu/PRS/Scans/Log_Summary/) | Uso y redistribución libres con cita | Gran corpus LAS; los archivos se leen de los ZIP anuales (las URL por archivo están caídas) |
| Datos de perforación FORGE 16A(78)-32 ([GDR 1283](https://gdr.openei.org/submissions/1283), [GDR 1296](https://gdr.openei.org/submissions/1296)) | CC BY 4.0 | CSV a 1 s / 10 s, surveys, reportes diarios. El enlace antiguo de data.gov está caído; usa GDR |
| Registros FORGE 16A(78)-32 ([GDR 1292](https://gdr.openei.org/submissions/1292)) | CC BY 4.0 | LAS/DLIS de hoyo abierto y revestido |
| Nuestro espejo en Hugging Face: [spud-ship-forge16a](https://huggingface.co/datasets/KoopaK/spud-ship-forge16a) | CC BY 4.0 (conserva las unidades de origen, indicadas por columna) | Registros, datos de perforación a 10 s y survey, por streaming bajo demanda |

## Tarjetas visuales

- **2.1** Diagrama clicable «agente + herramientas» junto a un visor de registros multipista
- **2.2** Gráfico en streaming: WOB, RPM, torque y ROP moviéndose juntos

## Bajo el capó

Ninguno programado para este módulo. *Opcional, para la ruta de ciencia de datos.*
