---
title: "Módulo 5 · Producción"
description: "Despliega y monitorea"
sidebar:
  label: "Resumen"
  order: 0
---

**Etapa del pozo:** Producción

**Paso del oficio:** Despliegue y monitoreo: ponlo a correr de verdad y vigila la deriva

**Disciplina:** Ingeniería de yacimientos / producción

## Historia de campo

> "Cada trimestre discutimos el P50. ¿Podría el pronóstico traer su incertidumbre y actualizarse solo?"
>
> *Cita ilustrativa, no una entrevista real.*

## Lo que vas a construir

| Lab | Lo que construyes | Estado |
|---|---|---|
| [5.1 De la base de datos de producción a P10/P50/P90](5-1/) | SQL sobre una base de datos pública de producción en el navegador; pronósticos Arps, estadísticos y de ML, con backtesting e intervalos. | Listo |
| [5.2 Atrapa el evento del pozo](5-2/) | Detección multivariada de anomalías sobre el conjunto 3W. | Listo |
| [5.3 Despáchalo: el Asistente Digital de Pozo](5-3/) | Une las piezas en una sola aplicación: API y servidor MCP, Docker, CI, seguimiento de experimentos y monitoreo de deriva, desplegada en un nivel gratuito de la nube. | Listo |

## Criterio de aceptación de ingeniería

En el backtest, la producción real cae dentro de la banda P10-P90 con una frecuencia parecida a la que la banda declara, en pozos excluidos del ajuste.

*Tú fijas los valores reales en la especificación de cada lab y los justificas.*

## Errores plantados

El paso de crítica de cada lab los esconde. Encuéntralos; cada uno está etiquetado por tipo de corrección (CODE, ENG, STAT, AI).

- **5.1** `CODE` Un join que cuenta dos veces los volúmenes mensuales
- **5.1** `ENG` Arps ajustado a través de meses de cierre
- **5.2** `STAT` Variables normalizadas con estadísticas del futuro
- **5.3** `CODE` Un secreto incrustado en la imagen de Docker; sin verificación de deriva

## Conjuntos de datos

| Conjunto | Licencia | Uso |
|---|---|---|
| [Sodir FactPages](https://factpages.sodir.no) | NLOD 2.0 | Producción por campo/pozo; SQL + pronósticos |
| [Centro de datos BCER (Columbia Británica)](https://www.bc-er.ca/data-reports/data-centre) | BCER Open Data Licence | SQL y análisis de declinación a escala |
| [Datos de producción de ANP Brasil](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/fase-de-desenvolvimento-e-producao) (copia armonizada no oficial: [lorenamelos/anp-oil-production](https://huggingface.co/datasets/lorenamelos/anp-oil-production)) | Datos abiertos de ANP: uso permitido con cita | SQL y ajustes de declinación a nivel de pozo; cuidado con las trampas de unidades de la ficha |
| [Petrobras 3W](https://github.com/petrobras/3W) | CC BY 4.0 | Detección de anomalías en eventos de pozo |

## Tarjetas visuales

- **5.1** Abanico de pronóstico que se actualiza al mover el deslizador de historia
- **5.2** Trazas de sensores con eventos que se iluminan
- **5.3** Diagrama de pipeline que se ilumina etapa por etapa

## Bajo el capó

Arps bayesiano e intervalos conformales; variantes de despliegue en AWS y Azure. *Opcional, para la ruta de ciencia de datos.*
