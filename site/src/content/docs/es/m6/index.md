---
title: "Módulo 6 · Intervención e integridad"
description: "Depura y critica"
sidebar:
  label: "Resumen"
  order: 0
---

**Etapa del pozo:** Intervención e integridad

**Paso del oficio:** Depuración y crítica del agente: diagnostica las fallas en la lógica del agente

**Disciplina:** Registros de producción, integridad de pozo, diagnóstico

## Historia de campo

> "Hay una anomalía de temperatura a 2,300 m. ¿Es una fuga, flujo cruzado o una herramienta mala? El agente dice que es fuga. ¿Tiene razón?"
>
> *Cita ilustrativa, no una entrevista real.*

## Lo que vas a construir

| Lab | Lo que construyes | Estado |
|---|---|---|
| [6.1 Leer la temperatura, escuchar el pozo](6-1/) | Detección de zonas de flujo con DTS (warmback) y de eventos con DAS. | Listo |
| [6.2 Leer la adherencia del cemento](6-2/) | Un intérprete de registros de cemento (CBL, CCL, mapa ultrasónico) que da la evidencia de cada intervalo y del tope de cemento. | Listo |
| [6.3 Critica al agente (lab central)](6-3/) | Una revisión completa de un diagnóstico hecho por un agente en los cuatro tipos de corrección: encuentra, prioriza y corrige cada error, escribe la revisión y compárala con la de un agente revisor. | Listo |

## Criterio de aceptación de ingeniería

Cada diagnóstico indica su evidencia, su intervalo de profundidad y la observación que lo demostraría falso.

*Tú fijas los valores reales en la especificación de cada lab y los justificas.*

## Errores plantados

El paso de crítica de cada lab los esconde. Encuéntralos; cada uno está etiquetado por tipo de corrección (CODE, ENG, STAT, AI).

- **6.1** `ENG` Línea base geotérmica equivocada
- **6.1** `CODE` Ejes de profundidad y tiempo intercambiados en un paso
- **6.2** `ENG` Caídas en las cuplas leídas como buena adherencia
- **6.2** `ENG` CBL alto llamado "sin cemento" donde el mapa ultrasónico dice sólido
- **6.2** `AI` Un tope de cemento y una aprobación de aislamiento sin respaldo
- **6.3** `CODE` Plantado en el código del diagnóstico
- **6.3** `ENG` Plantado en la física del diagnóstico
- **6.3** `STAT` Plantado en la validación del diagnóstico
- **6.3** `AI` Plantado en las afirmaciones del agente

## Conjuntos de datos

| Conjunto | Licencia | Uso |
|---|---|---|
| [Utah FORGE 16B(78)-32 DTS](https://gdr.openei.org/submissions/1617) | CC BY 4.0 | Interpretación de temperatura |
| [Serie DAS de Utah FORGE](https://data.openei.org/submissions/7503) | CC BY 4.0 (verificar por ítem) | Cascadas y eventos DAS (previsto; el lab 6.1 usa DAS sintético por ahora) |
| [Utah FORGE 16B(78)-32, evaluación de cemento](https://gdr.openei.org/submissions/1531) (revestidor de 11.75 in: CBL, VDL, mapa ultrasónico) | CC BY 4.0 | Interpretación de la adherencia del cemento |

## Tarjetas visuales

- **6.1** Cascada profundidad x tiempo (temperatura y DAS)
- **6.2** CBL, VDL y mapa ultrasónico alineados en profundidad, y luego la interpretación
- **6.3** Transcripción anotada con errores ocultos

## Bajo el capó

Fundamentos de cemento (índice de adherencia CBL/VDL); uplift causal de un workover (control sintético, DoWhy). *Opcional, para la ruta de ciencia de datos.*
