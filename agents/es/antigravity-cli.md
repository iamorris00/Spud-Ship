# Antigravity CLI (Google)

**Revisado: 2026-12-05.** Los agentes cambian rápido. Vuelve a abrir las fuentes antes de cada cohorte. Lo que no se confirmó en una página fuente está marcado "sin verificar".

> **Seguridad de los datos**
> - No pongas datos confidenciales de tu empresa (datos de pozos, informes, código, credenciales) en una herramienta de IA para consumidores. Antigravity CLI no es local: tus prompts van a Google. Su README dice que al usarlo permites que Google recopile y use tus datos de interacción, y que puedes desactivarlo en los ajustes.
> - Para datos confidenciales, usa un modelo local en tu laptop con otro agente (ver [la página de opciones](../README.es.md)) o una herramienta aprobada por tu empresa.
> - Los laboratorios del curso usan datos públicos, así que un modelo alojado sirve para ellos.

## Qué es

El agente de código de terminal de Google (comando `agy`). Edita archivos con tu permiso y ejecuta comandos. Reemplazó a Gemini CLI para individuos el 2026-06-18. Licencia: sin verificar.

## Costo y nivel gratuito

- La página de precios de Google lista un **plan individual de $0/mes**: acceso a la app, la CLI y las extensiones de IDE, con una "cuota base de agente renovada cada semana". Los límites exactos no se publican en esa página.
- Los planes de pago Google AI Pro y Ultra dan más cuota y más modelos.
- Blogs de terceros reportan unas 20 solicitudes de agente por día; reportado por la comunidad, sin verificar.
- Espacio en disco: sin verificar.

Fuentes: https://antigravity.google/pricing , https://developers.googleblog.com/en/an-important-update-transitioning-gemini-cli-to-antigravity-cli/

## Instalación en Windows / macOS / Linux

**macOS / Linux:**

```bash
curl -fsSL https://antigravity.google/cli/install.sh | bash
```

**Windows PowerShell:**

```powershell
irm https://antigravity.google/cli/install.ps1 | iex
```

**Windows CMD:**

```cmd
curl -fsSL https://antigravity.google/cli/install.cmd -o install.cmd && install.cmd && del install.cmd
```

Luego ejecuta `agy`. El primer arranque inicia sesión con Google (abre tu navegador). El mínimo de Windows para la app de escritorio es Windows 10 (64 bits); los mínimos de la CLI en sí: ver la documentación oficial.

Fuentes: https://antigravity.google/download , https://github.com/google-antigravity/antigravity-cli

## Que lea AGENTS.md

Compatible. Antigravity carga `AGENTS.md` o `GEMINI.md` de la carpeta del espacio de trabajo y de cada carpeta superior hasta la raíz del repositorio, y un `~/.gemini/AGENTS.md` global. **No** carga reglas de subcarpetas por debajo del espacio de trabajo. `AGENTS.md` no necesita frontmatter.

Fuente: https://antigravity.google/docs/rules.md

## Permisos: empezar con poco

Usa el modo de ejecución `default`: la CLI muestra un diff y pregunta antes de cada edición de archivo, y pregunta antes de cada comando de terminal. Pulsa Shift+Tab para recorrer los modos (`default`, `accept-edits`, `auto`, `plan`); la barra de estado muestra el actual. Desde v1.5.7 `agy` arranca en modo `auto` cuando tu cuenta y plataforma lo permiten, así que cambia primero a `default`: Shift+Tab hasta que el indicador desaparezca, o pon **Agent Mode** en `default` en `/config`. Usa `/permissions` para reglas allow, ask y deny. Evita `--dangerously-skip-permissions`.

Fuente: https://antigravity.google/docs/cli/modes.md

## Usar un modelo local

No disponible en la CLI según las páginas abiertas. Existe una ruta de modelos locales en el SDK de Antigravity (Python), no en la CLI: ver la documentación oficial, https://antigravity.google/docs/sdk/local-models . Para datos confidenciales usa un agente con soporte local de primera clase.

## Hacer el laboratorio 0.1 con él

1. Crea una carpeta de trabajo con una subcarpeta `data/`. Copia `data/samples/kgs/1032645681.las` de este repo a `data/well.las`, y copia el `AGENTS.md` de este repo a la carpeta. Ver [el README del starter](../../labs/0.1-first-tool/starter/README.md).
2. Abre una terminal en esa carpeta y ejecuta `agy`. Inicia sesión cuando lo pida. Pon el modo en `default` como en "Permisos: empezar con poco".
3. Pega primero el Nivel 3 de [PROMPTS.md](../../labs/0.1-first-tool/starter/PROMPTS.md) y revisa el brief contra `../spec.md`.
4. Prueba los Niveles 1 y 2. Lee cada diff y cada comando antes de aceptarlo.
5. Comprueba tú mismo el criterio de aceptación: cada curva muestra su unidad y su referencia de profundidad, los nulos (-999.25) son huecos, y la curva GR (sin unidad en el encabezado) se trata con honestidad. Pregunta al agente qué ejecutó para comprobar cada punto.

## Solución de problemas

1. **`agy: command not found`.** El binario está en `~/.local/bin` (Windows: `%LOCALAPPDATA%\agy\bin`) pero no en tu PATH. Añádelo y reinicia la terminal; la página oficial tiene los pasos exactos.
2. **Errores de keyring o cuelgue al iniciar.** La CLI guarda tokens en el llavero del sistema (Keychain, secret-service, Credential Manager). Desbloquea el llavero; en Linux sin pantalla debe haber una sesión D-Bus activa.
3. **Fallos de actualización o de bloqueo.** Ver la sección del autoactualizador de la misma página.

Fuente de los tres puntos: https://antigravity.google/docs/cli/troubleshooting.md

## Fuentes

Abiertas el 2026-12-05:

- https://developers.googleblog.com/en/an-important-update-transitioning-gemini-cli-to-antigravity-cli/
- https://github.com/google-antigravity/antigravity-cli (README)
- https://antigravity.google/download
- https://antigravity.google/pricing
- https://antigravity.google/docs/rules.md
- https://antigravity.google/docs/cli/modes.md
- https://antigravity.google/docs/cli/troubleshooting.md
- https://antigravity.google/docs/sdk/local-models.md
- Otros datos de la tabla: [AGENT_OPTIONS.md](../AGENT_OPTIONS.md)
