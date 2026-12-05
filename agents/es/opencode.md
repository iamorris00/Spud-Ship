# OpenCode

**Revisado: 2026-12-05.** Los agentes cambian rápido. Vuelve a abrir las fuentes antes de cada cohorte. Lo que no se confirmó en una página fuente está marcado "sin verificar".

> **Seguridad de los datos**
> - No pongas datos confidenciales de tu empresa (datos de pozos, informes, código, credenciales) en una herramienta de IA para consumidores. Un modelo alojado envía tus prompts y los archivos que el agente lee a los servidores del proveedor.
> - Para datos confidenciales, usa un modelo local en tu laptop (ver "Usar un modelo local" abajo) o una herramienta aprobada por tu empresa.
> - Ollama también ofrece modelos en la nube (nombres que terminan en `:cloud`) que corren en servidores de Ollama. Esos no son locales.
> - Los laboratorios del curso usan datos públicos, así que un modelo alojado sirve para ellos.

## Qué es

Un agente de código de código abierto con interfaz de terminal, app de escritorio e interfaz web. Puede usar muchos proveedores de modelos alojados o un modelo local con Ollama, LM Studio o vLLM. Licencia: MIT (de [AGENT_OPTIONS.md](../AGENT_OPTIONS.md)).

La documentación en opencode.ai describe ahora **OpenCode V2**. V1 usa otros nombres de campos de configuración; esta página sigue V2.

## Costo y nivel gratuito

- El agente es gratis.
- Un modelo local con Ollama no cuesta nada salvo tu hardware. OpenCode encuentra Ollama solo en `127.0.0.1:11434`.
- OpenCode Go es un plan de pago opcional: $10/mes.
- Modelos gratuitos alojados: sin verificar.
- Espacio en disco del agente: sin verificar. Modelos locales: varios GB cada uno (sin verificar).

## Instalación en Windows / macOS / Linux

**Windows.** La documentación dice "Windows package managers are not supported" (no se admiten gestores de paquetes de Windows). Descarga el binario independiente de la CLI para Windows (x64 o ARM64) o la versión Desktop desde los enlaces de https://opencode.ai/docs/ .

**macOS / Linux:**

```bash
curl -fsSL https://opencode.ai/v2/install | bash
```

**Cualquier sistema con Node.js:**

```bash
npm install -g @opencode/cli
```

**macOS con Homebrew:**

```bash
brew install anomalyco/tap/opencode-v2
```

Fuente de todos los comandos de instalación: https://opencode.ai/docs/

## Que lea AGENTS.md

No hay nada que configurar. OpenCode carga `AGENTS.md` de la carpeta actual y de cada carpeta superior hasta la raíz del proyecto, más un `~/.config/opencode/AGENTS.md` global. En una carpeta sin `AGENTS.md` lee `CLAUDE.md`.

Fuente: https://opencode.ai/docs/rules/

## Permisos: empezar con poco

Por defecto OpenCode **permite** todas las acciones (solo las lecturas de `.env` preguntan). Cámbialo antes de empezar. Pon esto en `opencode.jsonc`:

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "permissions": [
    { "action": "edit", "resource": "*", "effect": "ask" },
    { "action": "shell", "resource": "*", "effect": "ask" },
    { "action": "external_directory", "resource": "*", "effect": "ask" }
  ]
}
```

Ahora OpenCode pregunta antes de cada edición, cada comando de shell y cada acceso fuera del proyecto. Gana la última regla que coincide, así que añade reglas `allow` específicas (por ejemplo `git status *`) después de estas cuando confíes. El agente `plan` incluido también niega las ediciones, útil para planear primero.

Fuente: https://opencode.ai/docs/permissions/

## Usar un modelo local

Compatible. Inicia Ollama y descarga un modelo; OpenCode lo descubre sin cuenta:

```bash
ollama serve
ollama pull qwen3:8b
```

Luego elige el modelo con `/models`. LM Studio (`http://127.0.0.1:1234/v1`) también se descubre. `qwen3:8b` es el ejemplo de la documentación, no una recomendación del curso; su tamaño y calidad para estos laboratorios: sin verificar.

Instalar Ollama: Windows `irm https://ollama.com/install.ps1 | iex`, macOS/Linux `curl -fsSL https://ollama.com/install.sh | sh` (fuente: https://ollama.com/download).

Fuente: https://opencode.ai/docs/providers/

## Hacer el laboratorio 0.1 con él

1. Crea una carpeta de trabajo con una subcarpeta `data/`. Copia `data/samples/kgs/1032645681.las` de este repo a `data/well.las`, y copia el `AGENTS.md` de este repo a la carpeta para que se carguen las convenciones petroleras (nulos, referencia de profundidad, unidades). Ver [el README del starter](../../labs/0.1-first-tool/starter/README.md).
2. Añade a la carpeta el `opencode.jsonc` de "Permisos: empezar con poco".
3. Abre una terminal en la carpeta y ejecuta `opencode`. Elige un modelo con `/models` (o conecta un proveedor con `/connect`).
4. Sube la escalera de [PROMPTS.md](../../labs/0.1-first-tool/starter/PROMPTS.md): pega el Nivel 1, luego el 2, luego el 3. Lee cada edición y comando antes de aprobarlo.
5. Comprueba tú mismo el criterio de aceptación: cada curva muestra su unidad y su referencia de profundidad, los nulos (-999.25) son huecos, y la curva GR (sin unidad en el encabezado) se trata con honestidad. Pregunta al agente qué ejecutó para comprobar cada punto.

## Solución de problemas

1. **"No model is available for session".** No hay modelo seleccionado. Termina la configuración del proveedor con `/connect` y elige un modelo en `/models`.
2. **"Ollama has no models".** Asegúrate de que `ollama serve` esté corriendo y de haber descargado un modelo. OpenCode solo lista modelos cuyos metadatos de Ollama declaran la capacidad de completion, así que los modelos solo de embeddings nunca aparecen.
3. **Falla otra cosa.** Lee el registro en `~/.local/share/opencode/log/opencode.log`. Quita claves de API, prompts y contenido de archivos antes de compartirlo.

Fuentes de estos puntos: https://opencode.ai/docs/providers/ , https://opencode.ai/docs/troubleshooting/

## Fuentes

Abiertas el 2026-12-05:

- https://opencode.ai/docs/
- https://opencode.ai/docs/rules/
- https://opencode.ai/docs/permissions/
- https://opencode.ai/docs/providers/
- https://opencode.ai/docs/troubleshooting/
- https://ollama.com/download
- Licencia y otros datos de la tabla: [AGENT_OPTIONS.md](../AGENT_OPTIONS.md)
