# Claude Code (Anthropic)

**Revisado: 2026-12-05.** Los agentes cambian rápido. Vuelve a abrir las fuentes antes de cada cohorte. Lo que no se confirmó en una página fuente está marcado "sin verificar".

> **Seguridad de los datos**
> - No pongas datos confidenciales de tu empresa (datos de pozos, informes, código, credenciales) en una herramienta de IA para consumidores. Tus prompts y los archivos que Claude Code lee van al proveedor del modelo.
> - Para datos confidenciales, usa un modelo local en tu laptop con otro agente (ver [la página de opciones](../README.es.md)) o una herramienta aprobada por tu empresa.
> - Los laboratorios del curso usan datos públicos, así que un modelo alojado sirve para ellos.

## Qué es

El agente de código de Anthropic, disponible en la terminal, en IDEs (VS Code, JetBrains), como app de escritorio y en la web. Licencia: propietaria (no confirmada en una página en esta sesión).

## Costo y nivel gratuito

- Ningún plan gratuito incluye Claude Code.
- Pro cuesta $20/mes con pago mensual, o $17/mes con pago anual ($200 por adelantado). Claude Code forma parte de Pro.
- Se admiten proveedores de modelos de terceros en la CLI, VS Code y JetBrains: ver los detalles en la documentación.
- Espacio en disco: sin verificar.

Fuentes: https://claude.com/pricing , https://code.claude.com/docs/en/overview

## Instalación en Windows / macOS / Linux

**macOS / Linux / WSL:**

```bash
curl -fsSL https://claude.ai/install.sh | bash
```

**Windows PowerShell:**

```powershell
irm https://claude.ai/install.ps1 | iex
```

**Windows CMD:**

```cmd
curl -fsSL https://claude.ai/install.cmd -o install.cmd && install.cmd && del install.cmd
```

Otras rutas de la misma documentación: `brew install --cask claude-code` (macOS), `winget install Anthropic.ClaudeCode` (Windows), `npm install -g @anthropic-ai/claude-code`. Se recomienda Git for Windows en Windows nativo para que Claude Code pueda usar la herramienta Bash; sin él usa PowerShell. Luego ejecuta `claude` en la carpeta de tu proyecto e inicia sesión.

Fuente: https://code.claude.com/docs/en/setup

## Que lea AGENTS.md

Compatible. Claude Code lee `AGENTS.md` **solo cuando no existe un `CLAUDE.md` ni un `CLAUDE.local.md`** en la carpeta de trabajo o por encima. Este repo no tiene `CLAUDE.md`, así que `AGENTS.md` se carga. En una sesión interactiva ves una línea como `no CLAUDE.md found; AGENTS.md loaded: ...`. Para cargar ambos, escribe `/config` y pon **Project instructions** en `claude-md-and-agents-md`. Si mantienes un `CLAUDE.md`, la otra ruta es importar `AGENTS.md` desde él. Requiere una versión reciente (v2.1.277 o posterior); actualiza si falta el ajuste.

Fuente: https://code.claude.com/docs/en/memory

## Permisos: empezar con poco

Mantén el modo de permisos `default`: pregunta antes de la mayoría de ediciones, comandos de shell y solicitudes de red (se llama Manual en la CLI). Evita `acceptEdits` (acepta automáticamente ediciones y comandos de archivos comunes en la carpeta de trabajo), `auto` y `bypassPermissions` hasta que confíes en tu configuración. Usa el modo `plan` para explorar sin editar. Revisa o añade reglas con `/permissions`; las reglas de denegación como `Bash(git push *)` van en `permissions.deny` de tu archivo de ajustes.

Fuentes: https://code.claude.com/docs/en/permissions , https://code.claude.com/docs/en/settings

## Usar un modelo local

No está documentado en las páginas abiertas en esta sesión; la documentación dice que se admiten proveedores de terceros. Si un modelo local puede manejar Claude Code: sin verificar, ver la documentación oficial, https://code.claude.com/docs/en/overview . Para datos confidenciales usa un agente con soporte local de primera clase.

## Hacer el laboratorio 0.1 con él

1. Crea una carpeta de trabajo con una subcarpeta `data/`. Copia `data/samples/kgs/1032645681.las` de este repo a `data/well.las`, y copia el `AGENTS.md` de este repo a la carpeta. Ver [el README del starter](../../labs/0.1-first-tool/starter/README.md).
2. Abre una terminal en esa carpeta y ejecuta `claude`. Inicia sesión cuando lo pida. Confirma que aparece la línea "AGENTS.md loaded".
3. Pega primero el Nivel 3 de [PROMPTS.md](../../labs/0.1-first-tool/starter/PROMPTS.md) (pruébalo en modo `plan`) y revisa el brief contra `../spec.md`.
4. Prueba los Niveles 1 y 2 en modo `default`. Lee cada edición y comando antes de aprobarlo.
5. Comprueba tú mismo el criterio de aceptación: cada curva muestra su unidad y su referencia de profundidad, los nulos (-999.25) son huecos, y la curva GR (sin unidad en el encabezado) se trata con honestidad. Pregunta al agente qué ejecutó para comprobar cada punto.

## Solución de problemas

1. **`claude: command not found` o `'claude' is not recognized`.** La carpeta de instalación no está en tu PATH. Sigue "Fix your PATH" en https://code.claude.com/docs/en/troubleshoot-install
2. **No se carga AGENTS.md.** Un `CLAUDE.md` o `CLAUDE.local.md` en tu carpeta o por encima tiene prioridad; ajusta Project instructions con `/config`, o tu versión es anterior a v2.1.277. Fuente: https://code.claude.com/docs/en/memory
3. **En Windows el comando de instalación imprime texto de script y no instala nada.** Ejecuta el comando de instalación completo para tu shell (PowerShell o CMD). Fuente: https://code.claude.com/docs/en/troubleshoot-install

## Fuentes

Abiertas el 2026-12-05:

- https://code.claude.com/docs/en/overview
- https://code.claude.com/docs/en/setup
- https://code.claude.com/docs/en/memory
- https://code.claude.com/docs/en/permissions
- https://code.claude.com/docs/en/settings
- https://code.claude.com/docs/en/troubleshoot-install
- https://claude.com/pricing
- Otros datos de la tabla: [AGENT_OPTIONS.md](../AGENT_OPTIONS.md)
