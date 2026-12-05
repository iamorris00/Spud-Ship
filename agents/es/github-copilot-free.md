# GitHub Copilot Free

**Revisado: 2026-12-05.** Los agentes cambian rápido. Vuelve a abrir las fuentes antes de cada cohorte. Lo que no se confirmó en una página fuente está marcado "sin verificar".

> **Seguridad de los datos**
> - No pongas datos confidenciales de tu empresa (datos de pozos, informes, código, credenciales) en una herramienta de IA para consumidores. Copilot Free es un plan de consumo: los prompts y archivos van a GitHub y a sus proveedores de modelos.
> - Al registrarte en Copilot Free, quedan activadas por defecto las sugerencias que coinciden con código público y el uso de datos para mejorar el producto. Revísalo en los ajustes de Copilot.
> - Para datos confidenciales, usa un modelo local en tu laptop (ver "Usar un modelo local" abajo) o una herramienta aprobada por tu empresa.
> - Los laboratorios del curso usan datos públicos, así que Copilot Free sirve para ellos.

## Qué es

El asistente de IA de GitHub dentro de VS Code: autocompletado en línea, chat y un modo agente que puede editar archivos y ejecutar comandos. Licencia de la extensión: sin verificar (servicio propietario).

## Costo y nivel gratuito

- Copilot Free: $0, sin tarjeta de crédito. 2,000 autocompletados al mes y acceso a modelos de nivel básico. El uso de chat y agente es "limitado"; la página de planes no publica un número mensual.
- Existen planes de pago (la página de planes muestra Pro a $10 por usuario al mes).
- Espacio en disco (más VS Code): sin verificar.

Fuente: https://github.com/features/copilot/plans (abierta el 2026-12-05). El FAQ de la propia página dice que los usuarios Free están limitados a 2,000 autocompletados y modelos de nivel básico al mes.

## Instalación en Windows / macOS / Linux

1. Instala VS Code: ver la documentación oficial, https://code.visualstudio.com/download .
2. Abre VS Code e inicia sesión en GitHub: elige **Sign In** en la barra de título, o el menú Accounts de la barra de actividad y luego **Sign in to use GitHub Copilot**. Sin un plan, iniciar sesión inscribe a una cuenta elegible en Copilot Free.
3. Confirma que el icono de Copilot en la barra de estado muestra estado activo.

Los pasos son iguales en los tres sistemas. Crear la cuenta de GitHub te toca a ti; esta página no lo hace.

Fuente: https://code.visualstudio.com/docs/copilot/setup

## Que lea AGENTS.md

En VS Code, con el arnés (harness) Copilot, las instrucciones del proyecto vienen de `.github/copilot-instructions.md` o de `AGENTS.md`. Para comprobar que lo encuentra: ejecuta **Chat: Open Customizations** desde la paleta de comandos (Ctrl+Shift+P), abre la pestaña Instructions y confirma que el archivo aparece. Eso comprueba el descubrimiento, no que el agente siga las reglas. La documentación indica que el descubrimiento depende del arnés.

Fuente: https://code.visualstudio.com/docs/copilot/customization/custom-instructions

## Permisos: empezar con poco

En el campo de chat abre el selector de permisos. **Manual permissions** es el valor por defecto: revisas las acciones que ninguna regla o aprobación guardada cubre. Manual no significa que todo comando pregunte, así que lee cada aviso y elige **Allow Once** o **Skip**. Evita **Allow all**, que omite las confirmaciones normales, incluso para acciones destructivas. Para iniciar las sesiones nuevas en un nivel concreto, define `chat.defaultConfiguration` en los ajustes, por ejemplo `{ "approvals": "assisted" }` (un modelo decide qué necesita tu revisión; la documentación advierte que puede equivocarse). Tu organización puede restringir los niveles.

Fuentes: https://code.visualstudio.com/docs/agents/run/approvals , https://code.visualstudio.com/docs/copilot/agents/agent-tools

## Usar un modelo local

No es parte de Copilot Free en sí. VS Code puede añadir un modelo local mediante una extensión de proveedor de modelos como Ollama, o modelos en el dispositivo administrados por Copilot; los requisitos y si funciona en el plan Free: sin verificar. Ver la documentación oficial: https://code.visualstudio.com/docs/copilot/customization/language-models . Para datos confidenciales prefiere un agente con soporte local de primera clase (ver [la página de opciones](../README.es.md)).

## Hacer el laboratorio 0.1 con él

1. Crea una carpeta de trabajo con una subcarpeta `data/`. Copia `data/samples/kgs/1032645681.las` de este repo a `data/well.las`, y copia el `AGENTS.md` de este repo a la carpeta. Ver [el README del starter](../../labs/0.1-first-tool/starter/README.md).
2. Abre la carpeta en VS Code, inicia sesión en Copilot, abre Chat y cámbialo a modo agente. Confirma que `AGENTS.md` aparece en Chat: Open Customizations.
3. Mantén **Manual permissions**. Pega primero el Nivel 3 de [PROMPTS.md](../../labs/0.1-first-tool/starter/PROMPTS.md) y revisa el brief contra `../spec.md`.
4. Prueba los Niveles 1 y 2. Lee cada aviso de comando y edición antes de permitirlo.
5. Comprueba tú mismo el criterio de aceptación: cada curva muestra su unidad y su referencia de profundidad, los nulos (-999.25) son huecos, y la curva GR (sin unidad en el encabezado) se trata con honestidad. Pregunta al agente qué ejecutó para comprobar cada punto. El uso gratuito de chat y agente es limitado; si llegas al límite, espera o usa otro agente.

## Solución de problemas

1. **Falla el inicio de sesión o la organización restringe el acceso.** Ver la guía de solución de problemas de IA: https://code.visualstudio.com/docs/copilot/troubleshooting
2. **Se alcanzó el límite mensual.** Abre el panel de estado de Copilot en la barra de estado de VS Code para ver qué parte de tu cupo usaste. Detalles: https://code.visualstudio.com/docs/copilot/setup
3. **AGENTS.md no aparece en Instructions.** Asegúrate de haber abierto la carpeta que lo contiene y de que el arnés seleccionado sea Copilot. Fuente: https://code.visualstudio.com/docs/copilot/customization/custom-instructions

## Fuentes

Abiertas el 2026-12-05:

- https://github.com/features/copilot/plans
- https://code.visualstudio.com/docs/copilot/setup
- https://code.visualstudio.com/docs/copilot/customization/custom-instructions
- https://code.visualstudio.com/docs/agents/run/approvals
- https://code.visualstudio.com/docs/copilot/agents/agent-tools
- https://code.visualstudio.com/docs/copilot/customization/language-models
- https://code.visualstudio.com/docs/copilot/troubleshooting
- https://code.visualstudio.com/download
- Otros datos de la tabla: [AGENT_OPTIONS.md](../AGENT_OPTIONS.md)
