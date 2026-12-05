# Codex CLI (OpenAI)

**Revisado: 2026-12-05.** Los agentes cambian rápido. Vuelve a abrir las fuentes antes de cada cohorte. Lo que no se confirmó en una página fuente está marcado "sin verificar".

> **Seguridad de los datos**
> - No pongas datos confidenciales de tu empresa (datos de pozos, informes, código, credenciales) en una herramienta de IA para consumidores. Con un inicio de sesión de ChatGPT o una clave de API, tus prompts y los archivos que Codex lee van a OpenAI.
> - Para datos confidenciales, usa un modelo local en tu laptop (ver "Usar un modelo local" abajo) o una herramienta aprobada por tu empresa.
> - Los laboratorios del curso usan datos públicos, así que un modelo alojado sirve para ellos.

## Qué es

El agente de código de OpenAI que corre en tu terminal, en tu propia computadora. También existen una app de escritorio, extensiones de IDE y una versión en la nube. Licencia: Apache-2.0.

## Costo y nivel gratuito

- No hay nivel gratuito en el README. El uso requiere un plan ChatGPT Plus, Pro, Business, Edu o Enterprise, o una clave de API (configuración adicional, pago por uso).
- Precios de esos planes: sin verificar, no se abrieron en esta sesión.
- Espacio en disco: sin verificar.

Fuente: https://github.com/openai/codex (README, abierto el 2026-12-05)

## Instalación en Windows / macOS / Linux

**macOS / Linux:**

```bash
curl -fsSL https://chatgpt.com/codex/install.sh | sh
```

**Windows (PowerShell):**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"
```

Alternativas del mismo README: `npm install -g @openai/codex`, o `brew install --cask codex`. Luego ejecuta `codex` y elige **Sign in with ChatGPT**. Detalles de Windows (sandbox nativo, WSL): ver la documentación oficial, https://developers.openai.com/codex/windows .

Fuente: https://github.com/openai/codex

## Que lea AGENTS.md

No hay nada que configurar. Codex lee `AGENTS.md` antes de hacer cualquier trabajo: uno global en `~/.codex` (o `AGENTS.override.md` si existe), y luego uno por carpeta desde la raíz del proyecto hasta la carpeta actual. El tamaño combinado se limita por defecto a 32 KiB (`project_doc_max_bytes`). Verifica desde la raíz del repositorio:

```bash
codex --ask-for-approval never "Summarize the current instructions."
```

Fuente: https://learn.chatgpt.com/docs/agent-configuration/agents-md

## Permisos: empezar con poco

Ejecuta Codex con un sandbox de solo lectura y aprobación bajo petición:

```bash
codex --sandbox read-only --ask-for-approval on-request
```

En modo de solo lectura Codex puede leer y planear pero no cambiar archivos; cambia con `/permissions` cuando estés listo. La documentación describe el preset Auto (`--sandbox workspace-write --ask-for-approval on-request`) así: edita archivos y ejecuta comandos dentro de la carpeta de trabajo sin preguntar, y pregunta por ediciones fuera del espacio de trabajo o por acceso a la red. En este curso, quédate en solo lectura hasta que hayas leído el plan, y evita `--yolo` y `--ask-for-approval never`.

Fuente: https://developers.openai.com/codex/agent-approvals-security

## Usar un modelo local

Compatible. Codex puede correr contra un proveedor local, Ollama o LM Studio, cuando pasas `--oss`. Elige uno para una sola ejecución con `--local-provider`, o define un valor por defecto en `config.toml`:

```toml
oss_provider = "ollama"   # or "lmstudio"
```

Instalar Ollama: Windows `irm https://ollama.com/install.ps1 | iex`, macOS/Linux `curl -fsSL https://ollama.com/install.sh | sh` (fuente https://ollama.com/download). Qué modelo funciona bien con Codex en una laptop: sin verificar.

Fuente: https://developers.openai.com/codex/config-advanced

## Hacer el laboratorio 0.1 con él

1. Crea una carpeta de trabajo con una subcarpeta `data/`. Copia `data/samples/kgs/1032645681.las` de este repo a `data/well.las`, y copia el `AGENTS.md` de este repo a la carpeta. Ver [el README del starter](../../labs/0.1-first-tool/starter/README.md).
2. Abre una terminal en esa carpeta y ejecuta `codex --sandbox read-only --ask-for-approval on-request`. Inicia sesión cuando lo pida.
3. Pega el Nivel 3 de [PROMPTS.md](../../labs/0.1-first-tool/starter/PROMPTS.md) y revisa el brief contra `../spec.md`.
4. Permite escritura (`/permissions`) y prueba los Niveles 1 y 2. Lee cada edición y comando antes de aprobarlo.
5. Comprueba tú mismo el criterio de aceptación: cada curva muestra su unidad y su referencia de profundidad, los nulos (-999.25) son huecos, y la curva GR (sin unidad en el encabezado) se trata con honestidad. Pregunta a Codex qué ejecutó para comprobar cada punto.

## Solución de problemas

1. **No se carga nada de AGENTS.md.** Comprueba que estás en el repositorio correcto (`codex status` muestra la raíz del espacio de trabajo) y que el archivo no está vacío; Codex ignora los archivos vacíos.
2. **Aparece una guía equivocada.** Busca un `AGENTS.override.md` más arriba en el árbol o en tu carpeta de Codex; renómbralo o bórralo.
3. **Las instrucciones se cortan.** Sube `project_doc_max_bytes` o divide el archivo en carpetas anidadas.

Fuente de los tres puntos: https://learn.chatgpt.com/docs/agent-configuration/agents-md

## Fuentes

Abiertas el 2026-12-05:

- https://github.com/openai/codex (README)
- https://learn.chatgpt.com/docs/agent-configuration/agents-md
- https://developers.openai.com/codex/agent-approvals-security
- https://developers.openai.com/codex/config-advanced
- https://developers.openai.com/codex/windows
- https://ollama.com/download
- Otros datos de la tabla: [AGENT_OPTIONS.md](../AGENT_OPTIONS.md)
