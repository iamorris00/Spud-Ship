# Spec: <nombre de la herramienta o capacidad>

> Plantilla de spec petrolera. **El criterio de aceptación va primero.** Copia este archivo, llena todos los campos y borra las líneas de guía.
> Si un campo no aplica, escribe "No aplica" y una frase con la razón. No lo dejes en blanco.

## Criterio de aceptación

<Una frase, en los términos del usuario, que diga qué debe hacer la herramienta para ser útil en operaciones. Alguien ajeno debe poder decidir solo con esta frase si la herramienta pasó. Todavía sin métrica de modelo.>

## Objetivo

<Una o dos frases: qué hace la herramienta y a quién le ahorra tiempo.>

## Usuario

<Quién la usa, cuándo y qué decisión toma con el resultado (por ejemplo "un ingeniero de perforación en la reunión de la mañana").>

## Entradas

<Cada archivo o flujo que lee la herramienta: nombre, formato, origen, licencia. Nombra lo que NO está disponible (por ejemplo, no hay registro de densidad).>

## Referencia de profundidad

<Cada columna de profundidad nombra su referencia (KB, RT, GL, MSL) y si es MD o TVD. Si la fuente no lo dice, la herramienta muestra "desconocida" y nunca la adivina.>

## Unidades

<Unidad de origen de cada entrada, unidad de almacenamiento (SI) y dónde ocurre la conversión. Nunca conviertas en silencio. Di qué hace la herramienta cuando falta una unidad.>

## Nulos

<Los valores nulos de cada entrada (-999.25, -9999, celda vacía) y qué hace la herramienta con ellos. Los nulos se vuelven nulos reales al leer y nunca se grafican, promedian ni usan para entrenar.>

## Límites físicos

<Límites inferior y superior por magnitud (por ejemplo GR >= 0, porosidad 0-0.5, densidad 1.0-3.2 g/cm3) y los límites del instrumento que recortan los datos (por ejemplo un techo de resistividad). Di qué pasa con los valores fuera de los límites.>

## Separación por pozo

<Cómo se separa la validación por pozo (o por área en sísmica), nunca una partición aleatoria entre pozos. Si no hay modelo, escribe "No aplica: no hay modelo" y di qué lo cambiaría.>

## Fuera de alcance

<Lo que la herramienta no hará. Una línea por cosa. Esto evita que el agente agregue funciones que no pediste.>

## Prueba de aceptación

<Para cada capacidad: la entrada exacta, la acción exacta y el resultado esperado, escritos para que alguien que no escribió la spec pueda ejecutarlos y decir pasa o falla. Incluye un caso que debe ser rechazado o marcado.>
