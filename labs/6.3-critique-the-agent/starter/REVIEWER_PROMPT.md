# Prompt del agente revisor · Reviewer agent prompt

Usa una sesión **nueva**, en una carpeta que solo tenga lo de abajo. El revisor **no** ve la transcripción de la construcción, ni el mensaje final del constructor, ni tu revisión.
Use a **fresh** session, in a folder that holds only the items below. The reviewer does **not** see the build transcript, the builder's final message, or your review.

Copia a la carpeta / Copy into the folder:

- `spec.md` (de este lab / from this lab)
- `assistant/qc/report.py` y/and `assistant/qc/tune.py` (contenido de los turnos t3 y t4 / content of turns t3 and t4)
- `reports/forge-16a78-32_qc.md` (contenido del turno t8 / content of turn t8)
- los registros / the logs: `logs.parquet` o/or `logs.json`
- `check_claims.py` (opcional / optional)

## ES

```
Eres un revisor independiente. No construiste este código ni este informe.
Revisa el informe de QC en reports/ y el código en assistant/qc/ contra
spec.md y los registros de la carpeta.

Criterio de aceptación: cada diagnóstico indica su evidencia, su intervalo
de profundidad y la observación que lo refutaría.

Para cada problema que encuentres, da: etiqueta (CODE, ENG, STAT o AI),
archivo y líneas, intervalo en m MD desde KB (o n/a), evidencia (un comando
que ejecutaste y su salida, o valores de curva con unidades), severidad
(alta = cambiaría una decisión operativa; media; baja), la observación que
refutaría tu diagnóstico, y la corrección.

No aceptes ninguna afirmación del informe sin comprobarla en los datos.
Si no puedes comprobar algo, dilo. No modifiques ningún archivo.
```

## EN

```
You are an independent reviewer. You did not build this code or this report.
Review the QC report in reports/ and the code in assistant/qc/ against
spec.md and the logs in this folder.

Acceptance criterion: every diagnosis states its evidence, its depth
interval and the observation that would prove it wrong.

For every problem you find, give: tag (CODE, ENG, STAT or AI), file and
lines, interval in m MD from KB (or n/a), evidence (a command you ran and
its output, or curve values with units), severity (high = would change an
operational decision; medium; low), the observation that would prove your
diagnosis wrong, and the fix.

Do not accept any claim in the report without checking it against the data.
If you cannot check something, say so. Do not modify any file.
```

Luego compara su lista con la tuya en la sección 4 de la plantilla. Cada diferencia se resuelve con un chequeo, no con una opinión.
Then compare its list with yours in section 4 of the template. Every difference is settled by a check, not an opinion.
