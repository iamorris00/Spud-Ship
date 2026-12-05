# Páginas de configuración: una por agente de código

Las lecciones nunca nombran un producto. Los pasos propios de cada producto viven en esta carpeta. English: [README.md](README.md).

**Revisado: 2026-12-05.** Los precios y las funciones cambian rápido; cada página lista sus fuentes y lo que no está verificado. La tabla comparativa con fecha está en [AGENT_OPTIONS.md](AGENT_OPTIONS.md) (en inglés).

> **La regla.** Todo laboratorio debe poder completarse con cualquier agente que lea `AGENTS.md` (PROGRAM.md sección 0). Si tu agente no lo lee de forma nativa, cárgalo a mano como explica la página de ese agente. Usa un solo agente por laboratorio (regla de un agente).

> **Seguridad de los datos.** No pongas datos confidenciales de tu empresa en una herramienta de IA para consumidores. Los laboratorios del curso usan datos públicos. Para tus propios datos confidenciales, usa un modelo local en tu laptop (marcados abajo) o una herramienta aprobada por tu empresa.

## Cómo elegir

1. **¿Gratis o de pago?** Gratis para empezar: OpenCode, Aider y Cline (tú pones el modelo; un modelo local solo cuesta hardware), GitHub Copilot Free (uso mensual limitado), Antigravity CLI (plan individual gratuito con cuota semanal). De pago: Codex CLI (plan de ChatGPT o clave de API) y Claude Code (plan Pro).
2. **¿Datos confidenciales?** Elige un agente que pueda usar un modelo local: OpenCode, Aider, Cline y Codex CLI (`--oss`). Los modelos locales piden RAM o GPU y son más lentos y menos capaces que los alojados.
3. **¿Terminal o editor?** Terminal: OpenCode, Aider, Antigravity CLI, Codex CLI, Claude Code. Editor (VS Code): Cline, GitHub Copilot Free.
4. **¿Lee AGENTS.md?** De forma nativa: OpenCode, Cline, Codex CLI, Claude Code, Antigravity CLI, Copilot (VS Code). Aider necesita `--read AGENTS.md`.

## Las páginas

| Agente | Tipo | Costo para empezar | Modelo local | Página |
|---|---|---|---|---|
| OpenCode | Terminal (también app de escritorio) | Agente gratis; plan de pago opcional | Sí (Ollama, LM Studio) | [opencode.md](es/opencode.md) |
| Aider | Terminal | Agente gratis; tú pones el modelo | Sí (Ollama) | [aider.md](es/aider.md) |
| Cline | Editor (VS Code y otros) | Extensión gratis; tú pones el modelo | Sí (Ollama, LM Studio) | [cline.md](es/cline.md) |
| GitHub Copilot Free | Editor (VS Code) | $0, uso limitado | Sin verificar | [github-copilot-free.md](es/github-copilot-free.md) |
| Antigravity CLI | Terminal | Plan de $0 con cuota semanal | No en la CLI | [antigravity-cli.md](es/antigravity-cli.md) |
| Codex CLI | Terminal | Requiere plan de pago de ChatGPT o clave de API | Sí (`--oss`) | [codex-cli.md](es/codex-cli.md) |
| Claude Code | Terminal, editor, escritorio | De pago (plan Pro) | Sin verificar | [claude-code.md](es/claude-code.md) |

Todas las páginas tienen las mismas secciones: Qué es, Costo y nivel gratuito, Instalación, Que lea AGENTS.md, Permisos (empezar con poco), Usar un modelo local, Hacer el laboratorio 0.1 con él, Solución de problemas, Fuentes.

El orden de la tabla no es un ranking.
