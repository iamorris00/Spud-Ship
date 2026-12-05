# La escalera de prompts · The prompting ladder

Tres formas de pedir lo mismo. Prueba las tres con tu agente y compara lo que construye.
Three ways to ask for the same thing. Try all three with your agent and compare what it builds.

## Nivel 1 · Descríbelo / Level 1 · Describe it

**ES**
```
Tengo un archivo LAS en data/. Hazme una página web que muestre las curvas.
```
**EN**
```
I have a LAS file in data/. Make me a web page that shows the curves.
```

## Nivel 2 · Brief estructurado / Level 2 · Structured brief

**ES**
```
Construye un visor web de solo lectura para el archivo LAS en data/.
Criterio de aceptación: cada curva se muestra con su unidad y su referencia
de profundidad, y los valores nulos nunca se dibujan.
- Lee el archivo con lasio, no con un parser propio.
- El NULL del encabezado se convierte en hueco en la curva.
- La profundidad crece hacia abajo. Resistividad en escala logarítmica.
- Si el encabezado no declara la referencia de profundidad, muestra "desconocida".
Cuando termines, dime qué ejecutaste para comprobar cada punto.
```
**EN**
```
Build a read-only web viewer for the LAS file in data/.
Acceptance criterion: every curve is shown with its unit and depth reference,
and nulls are never drawn.
- Read the file with lasio, not a hand-written parser.
- The header NULL value becomes a gap in the curve.
- Depth increases downward. Resistivity on a log scale.
- If the header declares no depth reference, show "unknown".
When you finish, tell me what you ran to check each point.
```

## Nivel 3 · La IA escribe el prompt, tú lo revisas / Level 3 · The AI writes the prompt, you review it

**ES**
```
Quiero un visor web para archivos LAS. Antes de escribir código, escribe tú
el brief: criterio de aceptación, entradas, unidades, nulos, referencia de
profundidad y qué queda fuera de alcance. Espera a que lo apruebe.
```
**EN**
```
I want a web viewer for LAS files. Before writing any code, write the brief
yourself: acceptance criterion, inputs, units, nulls, depth reference and
what is out of scope. Wait for my approval.
```

Revisa el brief del nivel 3 con la plantilla de `../spec.md`. ¿Le falta algo?
Review the level-3 brief against the template in `../spec.md`. Is anything missing?
