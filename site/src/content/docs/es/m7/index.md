---
title: "Módulo 7 · P&A"
description: "Entrega y retiro"
sidebar:
  label: "Resumen"
  order: 0
---

**Etapa del pozo:** P&A

**Paso del oficio:** Entrega y retiro: documenta, evalúa y da de baja una herramienta

**Disciplina:** Abandono, regulación

## Historia de campo

> "Tres reguladores, tres idiomas, un pozo por abandonar. ¿Qué barreras necesito?"
>
> *Cita ilustrativa, no una entrevista real.*

## Lo que vas a construir

| Lab | Lo que construyes | Estado |
|---|---|---|
| [7.1 Pregunta a la regulación, y verifica la respuesta](7-1/) | RAG multilingüe sobre normas de P&A (EN/ES/PT/NO) y los reportes del propio pozo, con citas, evaluado contra un conjunto dorado de preguntas y respuestas. | Listo |
| [7.2 Retira tu herramienta](7-2/) | Un informe de ingeniería trazable generado por el Asistente, con su model card, documento de entrega y plan de baja. | Listo |

## Criterio de aceptación de ingeniería

Cada respuesta cita la cláusula en la que se apoya, y ninguna pregunta del conjunto dorado se responde con la jurisdicción equivocada.

*Tú fijas los valores reales en la especificación de cada lab y los justificas.*

## Errores plantados

El paso de crítica de cada lab los esconde. Encuéntralos; cada uno está etiquetado por tipo de corrección (CODE, ENG, STAT, AI).

- **7.1** `AI` Una sección citada que no dice eso; una pregunta colombiana respondida con la norma de EE. UU.
- **7.2** `AI` Una model card que afirma validación en pozos que el modelo nunca vio

## Conjuntos de datos

| Conjunto | Licencia | Uso |
|---|---|---|
| [BSEE 30 CFR 250 Subparte Q](https://www.ecfr.gov/current/title-30/chapter-II/subchapter-B/part-250/subpart-Q) | Dominio público de EE. UU. | Corpus en inglés |
| [Regulaciones de Havtil (inglés)](https://www.havtil.no/en/regulations/) | Reutilización permitida citando a Havtil | Corpus noruego (en lugar de NORSOK, de pago) |
| Colombia MinEnergía Res. 40164 de 2026 y Res. 40537/2024 | Ley pública | Corpus en español |
| Brasil ANP Res. 46/2016 (SGIP) y 817/2020 | Ley pública; datos abiertos de ANP con cita | Corpus en portugués (previsto: texto oficial aún no obtenido) |

No usar en RAG: NORSOK D-010 ni las guías de OEUK (de pago). Solo citar.

## Tarjetas visuales

- **7.1** Flujo RAG clicable: fragmentar, embeber, recuperar, responder, con una vista lado a lado «¿está fundamentada?»
- **7.2** Animación de cierre «Ciclo de vida de la herramienta», de la especificación a P&A

## Bajo el capó

Un agente de documentación de barreras; mapa de riesgo de pozos huérfanos; estimador de costos de P&A. *Opcional, para la ruta de ciencia de datos.*
