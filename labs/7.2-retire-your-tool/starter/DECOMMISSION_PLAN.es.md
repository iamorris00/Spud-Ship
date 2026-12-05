# Plan de baja: <nombre de la herramienta>

> Plantilla, lab 7.2. Piensa en un P&A: apaga a propósito, conserva los registros, corta los accesos, verifica.

## 1. Por qué y cuándo
Disparador (se fue el responsable, la reemplazaron, ya no existen los datos, demasiado riesgo): `<...>`. Fecha: `<...>`

## 2. Inventario: quién todavía la usa
> TODO(human): busca, no recuerdes. Revisa tareas programadas, configuraciones de agente y MCP (`grep -r <nombre>`), tableros, otros repos, personas. Un usuario olvidado es una barrera con fuga.

| Quién la llama | Cómo lo encontraste | Reemplazo o aviso enviado |
|---|---|---|

## 3. Congelar
Etiqueta el último commit (`git tag retired-<fecha>`), anota su sha, detén las entradas nuevas.

## 4. Archivar
> Guarda lo que un auditor necesita: informes, model card, entrega, lista de sha256 de entradas, el código etiquetado. Dónde, por cuánto tiempo, quién es dueño del archivo.

## 5. Apagar y cortar accesos
> Detén servicios y tareas, quítala de las configuraciones de agente/MCP, revoca credenciales.

## 6. Verificar
> TODO(human): un comando o revisión que muestre que nada la llama (p. ej. una llamada falla con el error esperado; los logs no muestran solicitudes en N días).

## 7. Reversa
> Cómo volver a levantarla desde el archivo, y hasta cuándo.

## 8. Firma
Responsable, fecha, quién verificó.
