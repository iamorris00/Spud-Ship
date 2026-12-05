# Aider

**Revisado: 2026-12-05.** Los agentes cambian rápido. Vuelve a abrir las fuentes antes de cada cohorte. Lo que no se confirmó en una página fuente está marcado "sin verificar".

> **Seguridad de los datos**
> - No pongas datos confidenciales de tu empresa (datos de pozos, informes, código, credenciales) en una herramienta de IA para consumidores. Un modelo alojado envía tus prompts y los archivos del chat a los servidores del proveedor.
> - Para datos confidenciales, usa un modelo local en tu laptop (ver "Usar un modelo local" abajo) o una herramienta aprobada por tu empresa.
> - Ollama también ofrece modelos en la nube (nombres que terminan en `:cloud`) que corren en servidores de Ollama. Esos no son locales.
> - Los laboratorios del curso usan datos públicos, así que un modelo alojado sirve para ellos.

## Qué es

Programación en pareja con IA en tu terminal. Aider edita los archivos que añades al chat y registra cada cambio en git, así que todo cambio se puede revisar o deshacer. Se conecta a casi cualquier modelo, alojado o local. Licencia: Apache-2.0 (de [AGENT_OPTIONS.md](../AGENT_OPTIONS.md)).

## Costo y nivel gratuito

- El agente es gratis. Tú pones el modelo: uno local (gratis, usa tu hardware) o una clave de API de un proveedor (pago por uso al proveedor).
- No tiene nivel gratuito alojado propio.
- Espacio en disco (Python más dependencias): sin verificar.

## Instalación en Windows / macOS / Linux

**Windows (PowerShell):**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://aider.chat/install.ps1 | iex"
```

**macOS / Linux:**

```bash
curl -LsSf https://aider.chat/install.sh | sh
```

**Cualquier sistema con Python 3.8–3.13 ya instalado:**

```bash
python -m pip install aider-install
aider-install
```

Estos instalan aider en su propio entorno de Python (y Python 3.12 si hace falta).

Fuente de todos los comandos de instalación: https://aider.chat/docs/install.html

## Que lea AGENTS.md

Aider no documenta soporte nativo de `AGENTS.md`. Cárgalo como archivo de convenciones de solo lectura:

```bash
aider --read AGENTS.md
```

O cárgalo siempre añadiendo esta línea a `.aider.conf.yml` en la carpeta del proyecto:

```yaml
read: AGENTS.md
```

Fuente: https://aider.chat/docs/usage/conventions.html

## Permisos: empezar con poco

Aider no tiene un interruptor de aprobación por edición. Edita los archivos directamente en su modo "code" por defecto. Mantén el control así:

- **Planea primero en modo ask.** `/ask` (un mensaje) o `/chat-mode ask` (fijo): aider habla de tu código pero nunca lo cambia. Vuelve con `/chat-mode code`.
- **Deja git activo.** Aider registra cada cambio que hace, y `/undo` descarta el último. No uses `--no-git` ni `--no-auto-commits` mientras aprendes.
- **Nunca uses `--yes-always`** ("Always say yes to every confirmation": responde sí a todo).
- Para que aider no sugiera comandos de shell: `--no-suggest-shell-commands`.

Fuentes: https://aider.chat/docs/usage/modes.html , https://aider.chat/docs/git.html , https://aider.chat/docs/config/options.html

## Usar un modelo local

Compatible mediante Ollama. Comandos de la documentación (sintaxis de shell para macOS/Linux; la línea de Windows usa `setx`):

```bash
export OLLAMA_API_BASE=http://127.0.0.1:11434   # Mac/Linux
setx OLLAMA_API_BASE http://127.0.0.1:11434     # Windows, reinicia la terminal tras setx
ollama pull <model>
OLLAMA_CONTEXT_LENGTH=8192 ollama serve
aider --model ollama_chat/<model>
```

Usa `ollama_chat/` en lugar de `ollama/`. La documentación sube la ventana de contexto a 8k tokens; las ventanas pequeñas dan problemas con código. Qué modelo sirve para estos laboratorios en una laptop: sin verificar.

Instalar Ollama: Windows `irm https://ollama.com/install.ps1 | iex`, macOS/Linux `curl -fsSL https://ollama.com/install.sh | sh` (fuente: https://ollama.com/download).

Fuente: https://aider.chat/docs/llms/ollama.html

## Hacer el laboratorio 0.1 con él

1. Crea una carpeta de trabajo con una subcarpeta `data/`. Copia `data/samples/kgs/1032645681.las` de este repo a `data/well.las`, y copia el `AGENTS.md` de este repo a la carpeta para que se carguen las convenciones petroleras (nulos, referencia de profundidad, unidades). Ver [el README del starter](../../labs/0.1-first-tool/starter/README.md).
2. Ejecuta `git init` en la carpeta para que aider pueda registrar cambios y hacer `/undo`.
3. Inicia aider con las convenciones cargadas: `aider --read AGENTS.md` (añade `--model ...` con tu modelo).
4. Sube la escalera de [PROMPTS.md](../../labs/0.1-first-tool/starter/PROMPTS.md): envía primero el Nivel 3 con `/ask`, luego los Niveles 1 y 2 en modo code. Lee cada commit; haz `/undo` de lo que no te guste.
5. Comprueba tú mismo el criterio de aceptación: cada curva muestra su unidad y su referencia de profundidad, los nulos (-999.25) son huecos, y la curva GR (sin unidad en el encabezado) se trata con honestidad. Pregunta a aider qué ejecutó para comprobar cada punto.

## Solución de problemas

1. **"aider: The term 'aider' is not recognized..." (frecuente en Windows).** Ejecuta `python -m aider`, o reinstala con `aider-install`, uv o pipx. Fuente: https://aider.chat/docs/troubleshooting/aider-not-found.html
2. **Aider ignora las convenciones.** Comprueba que `AGENTS.md` se añadió como solo lectura al iniciar (`--read AGENTS.md` o `read:` en `.aider.conf.yml`). Fuente: https://aider.chat/docs/usage/conventions.html
3. **El modelo local pierde el hilo del código.** La ventana de contexto de Ollama es muy pequeña. Inicia el servidor con `OLLAMA_CONTEXT_LENGTH=8192 ollama serve` como en la documentación. Fuente: https://aider.chat/docs/llms/ollama.html

## Fuentes

Abiertas el 2026-12-05:

- https://aider.chat/docs/install.html
- https://aider.chat/docs/usage/conventions.html
- https://aider.chat/docs/usage/modes.html
- https://aider.chat/docs/git.html
- https://aider.chat/docs/config/options.html
- https://aider.chat/docs/llms/ollama.html
- https://aider.chat/docs/troubleshooting/aider-not-found.html
- https://github.com/Aider-AI/aider (README)
- https://ollama.com/download
- Licencia y otros datos de la tabla: [AGENT_OPTIONS.md](../AGENT_OPTIONS.md)
