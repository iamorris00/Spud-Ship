---
title: "Módulo 3 · Perforación"
description: "Constrúyelo paso a paso"
sidebar:
  label: "Resumen"
  order: 0
---

**Etapa del pozo:** Perforación

**Paso del oficio:** Construcción: pasos pequeños, una verificación en cada punto de revestimiento

**Disciplina:** Ingeniería de perforación

## Historia de campo

> "La ROP cayó y nadie lo notó en seis horas. ¿Nos lo habrían dicho los datos?"
>
> *Cita ilustrativa, no una entrevista real.*

## Lo que vas a construir

| Lab | Lo que construyes | Estado |
|---|---|---|
| [3.1 Predice la ROP](3-1/) | Ingeniería de variables y un modelo de ROP con gradient boosting, con división por pozo. | Ola 2 |
| [3.2 Alerta temprana de influjo y pega de tubería](3-2/) | Un detector de anomalías en capas: umbral → estadístico → ML. | Ola 2 |
| [3.3 Los reportes diarios de perforación hablan](3-3/) | Procesa los PDF de reportes diarios de perforación, extrae y resume eventos (NLP/LLM). | Ola 3 |

## Criterio de aceptación de ingeniería

La alarma de influjo se mantiene bajo un límite de falsas alarmas por turno que un perforador toleraría, con el tiempo de anticipación que exige el procedimiento de control de pozo. La exactitud se reporta solo después.

*Tú fijas los valores reales en la especificación de cada lab y los justificas.*

## Errores plantados

El paso de crítica de cada lab los esconde. Encuéntralos; cada uno está etiquetado por tipo de corrección (CODE, ENG, STAT, AI).

- **3.1** `STAT` División aleatoria entre pozos
- **3.2** `ENG` Flujo de retorno en las conexiones marcado como influjo
- **3.2** `STAT` Umbral ajustado sobre el evento de prueba
- **3.3** `AI` Un evento y una profundidad que no están en el reporte

## Conjuntos de datos

| Conjunto | Licencia | Uso |
|---|---|---|
| Datos de perforación FORGE 16A(78)-32 ([GDR 1283](https://gdr.openei.org/submissions/1283), [GDR 1296](https://gdr.openei.org/submissions/1296)) | CC BY 4.0 | CSV a 1 s / 10 s, surveys, reportes diarios. El enlace antiguo de data.gov está caído; usa GDR |
| Nuestro espejo en Hugging Face: [spud-ship-forge16a](https://huggingface.co/datasets/KoopaK/spud-ship-forge16a) | CC BY 4.0 (conserva las unidades de origen, indicadas por columna) | Registros, datos de perforación a 10 s y survey, por streaming bajo demanda |
| [DataDRILL](https://zenodo.org/records/12759014) | CC BY 4.0 | Detección de influjos (probablemente simulado) |
| [Benchmark de ROP de Volve (UiS)](https://hdl.handle.net/11250/2731307) | Equinor Open Data Licence: uso comercial permitido con atribución a Equinor; los datos nunca se pueden vender | Línea base de ROP |
| [Pega de tubería en series de tiempo (TSPP)](https://github.com/promiseeee/Time-series-stuck-pipe-prediction) | Derivado de Volve con sus propios términos no comerciales | Referencia, solo enlace |

## Tarjetas visuales

- **3.1** «División aleatoria vs por pozo»: mira cómo se desploma la métrica
- **3.2** Banda de anomalía sobre volumen de tanques / carga al gancho
- **3.3** Pipeline clicable «Del PDF a eventos estructurados»

## Bajo el capó

Un agente que maneja el simulador [OpenLab Drilling](https://openlab.app) (cuenta web gratuita; el cliente no es redistribuible). *Opcional, para la ruta de ciencia de datos.*
