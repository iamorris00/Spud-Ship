# Cline

**Revisado: 2026-12-05.** Los agentes cambian rápido. Vuelve a abrir las fuentes antes de cada cohorte. Lo que no se confirmó en una página fuente está marcado "sin verificar".

> **Seguridad de los datos**
> - No pongas datos confidenciales de tu empresa (datos de pozos, informes, código, credenciales) en una herramienta de IA para consumidores. Un modelo alojado envía tus prompts y los archivos que el agente lee a los servidores del proveedor.
> - Para datos confidenciales, usa un modelo local en tu laptop (ver "Usar un modelo local" abajo) o una herramienta aprobada por tu empresa.
> - Los laboratorios del curso usan datos públicos, así que un modelo alojado sirve para ellos.

## Qué es

Un agente de código con IA que vive dentro de tu editor (VS Code, Cursor, Windsurf, VSCodium y Antigravity; también existe un plugin para JetBrains). También se listan una app de escritorio, una CLI y un SDK. Tú pones el acceso al modelo: una clave de proveedor o un modelo local. Licencia: Apache-2.0 (de [AGENT_OPTIONS.md](../AGENT_OPTIONS.md)).

## Costo y nivel gratuito

- La extensión es gratis; tú pones una clave de proveedor o un modelo local (Ollama y LM Studio están documentados).
- La documentación también lista un proveedor Cline con cobro por uso, una suscripción de precio fijo llamada ClinePass y una página "Cline Free Models". Sus precios y límites: sin verificar, ver https://docs.cline.bot/getting-started/installing-cline .
- No se confirmó un nivel gratuito alojado en esta revisión.
- Espacio en disco (más el editor): sin verificar.

## Instalación en Windows / macOS / Linux

La documentación da un solo flujo para todos los sistemas. Instala la extensión desde el propio editor:

1. En VS Code (o Cursor, Windsurf, VSCodium), pulsa Ctrl+Shift+X (Cmd+Shift+X en macOS).
2. Busca **Cline** y haz clic en **Install**.
3. Abre Cline desde la barra lateral de extensiones y completa la configuración del proveedor en los ajustes de Cline.

Windsurf y VSCodium usan Open VSX; el flujo es el mismo. Para JetBrains: Settings, Plugins, Marketplace, busca Cline, Install, reinicia.

Alternativa por CLI (requiere Node.js 20 o superior):

```bash
npm install -g cline
cline auth
cline
```

La app de escritorio existe para macOS y Windows (Windows en beta): ver https://cline.bot/desktop . Instalar VS Code: ver la documentación oficial, https://code.visualstudio.com/download .

Fuente: https://docs.cline.bot/getting-started/installing-cline

## Que lea AGENTS.md

No hay nada que configurar. Cline detecta `AGENTS.md` en la raíz del proyecto y un `~/.agents/AGENTS.md` global. Sus propias reglas viven en `.clinerules`.

Fuente: https://docs.cline.bot/customization/cline-rules

## Permisos: empezar con poco

En los ajustes de Auto Approve de Cline, activa solo **Read project files**. Deja desactivados **Edit project files**, **Execute safe commands**, **Execute all commands**, navegador y MCP, para que Cline pregunte antes de cada edición y comando. Nunca actives el modo YOLO (aprueba todo, incluso comandos fuera de tu espacio de trabajo). Si más adelante activas las ediciones, usa Checkpoints para poder revertir. El modo Plan deja que Cline lea y converse sin cambiar archivos ni ejecutar comandos; el modo Act le deja trabajar.

Fuentes: https://docs.cline.bot/features/auto-approve , https://docs.cline.bot/features/plan-and-act

## Usar un modelo local

Compatible. Instala Ollama (Windows `irm https://ollama.com/install.ps1 | iex`, macOS/Linux `curl -fsSL https://ollama.com/install.sh | sh`; fuente https://ollama.com/download) y luego:

1. `ollama pull <model-name>`
2. En Cline Settings elige el proveedor **Ollama**, URL base `http://localhost:11434`, y escoge el modelo.
3. Activa **Use Compact Prompt** en Settings, Features.

LM Studio también es compatible (servidor por defecto `http://localhost:1234`). La documentación sugiere 16-32 GB de RAM para modelos pequeños cuantizados. Qué modelo sirve para estos laboratorios: sin verificar.

Fuente: https://docs.cline.bot/provider-config/ollama

## Hacer el laboratorio 0.1 con él

1. Crea una carpeta de trabajo con una subcarpeta `data/`. Copia `data/samples/kgs/1032645681.las` de este repo a `data/well.las`, y copia el `AGENTS.md` de este repo a la carpeta para que se carguen las convenciones petroleras. Ver [el README del starter](../../labs/0.1-first-tool/starter/README.md).
2. Abre la carpeta en VS Code y abre Cline. Configura Auto Approve como en "Permisos: empezar con poco".
3. Empieza en modo Plan. Pega el Nivel 3 de [PROMPTS.md](../../labs/0.1-first-tool/starter/PROMPTS.md) y revisa el brief que escribe contra `../spec.md`.
4. Cambia a modo Act y prueba los Niveles 1 y 2. Lee cada edición y comando antes de aprobarlo.
5. Comprueba tú mismo el criterio de aceptación: cada curva muestra su unidad y su referencia de profundidad, los nulos (-999.25) son huecos, y la curva GR (sin unidad en el encabezado) se trata con honestidad. Pregunta a Cline qué ejecutó para comprobar cada punto.

## Solución de problemas

1. **Falla la conexión con Ollama.** Asegúrate de que Ollama esté corriendo y de que `http://localhost:11434` responda; si falta el modelo, ejecuta `ollama pull <model-name>`. Fuente: https://docs.cline.bot/provider-config/ollama
2. **Cline no sigue AGENTS.md.** Comprueba que el archivo esté en la raíz del proyecto que abriste en el editor, no en una carpeta superior. Fuente: https://docs.cline.bot/customization/cline-rules
3. **Errores de red o proxy en una red corporativa.** Ver la página oficial https://docs.cline.bot/troubleshooting/networking-and-proxies .

## Fuentes

Abiertas el 2026-12-05:

- https://docs.cline.bot/getting-started/installing-cline
- https://docs.cline.bot/customization/cline-rules
- https://docs.cline.bot/features/auto-approve
- https://docs.cline.bot/features/plan-and-act
- https://docs.cline.bot/provider-config/ollama
- https://docs.cline.bot/troubleshooting/networking-and-proxies
- https://github.com/cline/cline (README)
- https://ollama.com/download
- Licencia y otros datos de la tabla: [AGENT_OPTIONS.md](../AGENT_OPTIONS.md)
