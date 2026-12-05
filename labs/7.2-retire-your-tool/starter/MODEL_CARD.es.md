# Model card: <nombre de la herramienta o componente>

> Plantilla, lab 7.2. Reemplaza cada `<...>`. Borra las líneas de guía (que empiezan con `>`) al terminar.
> Un ejemplo lleno y honesto: `examples/MODEL_CARD_qc.md`. Cada afirmación necesita un archivo, un commit y un comando.

**Versión / commit:** `<versión>` / `<commit de git>`

## 1. Qué es
> ¿Basada en reglas, modelo entrenado, o ambos? Si no hay modelo entrenado, dilo en negrita.
- Componente y archivo: `<ruta>`
- Tipo: `<reglas | modelo entrenado | ambos>`
- Responsable (un rol, no solo una persona) y contacto: `<rol, canal>`

## 2. Uso previsto y fuera de alcance
> Una frase sobre para qué sirve. Luego para qué NO debe usarse.

## 3. Con qué se probó (y nada más)
> TODO(human): lista SOLO los pozos o archivos que aparecen en una prueba que puedas volver a correr. Abre la carpeta de pruebas y copia los nombres. Un dataset en un manifiesto, o un pozo que el agente "recuerda", no está probado.

| Archivo / pozo | Real o sintético | sha256 (primeros 8) | Comando que lo prueba |
|---|---|---|---|

**No probado en:** `<lista explícita>`

## 4. Límites conocidos, con números
> "Puede perder picos pequeños" no es un límite. "No reporta picos de una muestra menores de 100 gAPI en esta curva GR (0 de 5)" sí.

| Límite | Evidencia (archivo, comando) |
|---|---|

## 5. Cómo verificarlo tú mismo
> Comandos que un extraño pueda pegar.

## 6. Cuándo dejar de usarla
