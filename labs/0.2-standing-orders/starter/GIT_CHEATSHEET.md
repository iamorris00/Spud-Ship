# Git: el botón de deshacer · Git: the undo button

Cinco comandos bastan para este lab. Ejecútalos en la carpeta del proyecto.
Five commands are enough for this lab. Run them in the project folder.

| Comando / Command | ES | EN |
|---|---|---|
| `git status` | Qué cambió desde el último commit. Ejecútalo antes y después de cada tarea del agente. | What changed since the last commit. Run it before and after every agent task. |
| `git diff` | Las líneas exactas que cambiaron. | The exact lines that changed. |

## commit · guardar un punto / save a point

```bash
git add AGENTS.md add_tvd.py
git commit -m "Add TVD from survey (MD m KB -> TVD m RKB)"
```

**ES:** Un commit es una foto del proyecto a la que siempre puedes volver. Haz uno antes de pedirle algo al agente y otro por cada cambio que aceptes.
**EN:** A commit is a snapshot of the project you can always go back to. Make one before you ask the agent for anything, and one for each change you accept.

## branch · trabajar aparte / work on the side

```bash
git switch -c try-tvd      # crear la rama y pasarse a ella / create the branch and switch to it
git switch main            # volver / go back
git branch -D try-tvd      # descartar la rama entera / throw the whole branch away
```

**ES:** Deja que el agente experimente en una rama. Si sale mal, vuelves a `main` y borras la rama; `main` nunca se enteró.
**EN:** Let the agent experiment on a branch. If it goes wrong, switch back to `main` and delete the branch; `main` never knew.

## restore · deshacer lo que no tiene commit / undo what is not committed

```bash
git restore data/logs.json   # un archivo / one file
git restore .                # todo / everything
```

**ES:** Devuelve el archivo a como estaba en el último commit. Lo que el agente cambió y tú no confirmaste se pierde: es justo lo que quieres cuando sobrescribió tus datos.
**EN:** Puts the file back as it was at the last commit. Whatever the agent changed and you did not commit is gone: exactly what you want when it overwrote your data.

## revert · deshacer un commit / undo a commit

```bash
git log --oneline            # busca el id del commit / find the commit id
git revert a1b2c3d           # crea un commit nuevo que lo deshace / makes a new commit that undoes it
```

**ES:** El commit malo queda en la historia, y otro commit lo anula. Nada se borra, así que es seguro incluso en una rama compartida.
**EN:** The bad commit stays in the history and another commit cancels it. Nothing is deleted, so it is safe even on a shared branch.

## log · el reporte diario / the daily log

```bash
git log --oneline            # una línea por commit / one line per commit
git log -p -- data/          # qué cambió en data/, y cuándo / what changed under data/, and when
```

**ES:** El historial es el reporte diario del proyecto: quién cambió qué y cuándo. Si `git log -- data/` muestra algo después de tu commit de datos, alguien tocó la entrada.
**EN:** The history is the project's daily log: who changed what, and when. If `git log -- data/` shows anything after your data commit, something touched the input.

---

¿Restore o revert? · Restore or revert?

| Situación / Situation | Comando / Command |
|---|---|
| El cambio no tiene commit / The change is not committed | `git restore <file>` |
| El cambio ya tiene commit / The change is committed | `git revert <commit>` |
| Todo un experimento salió mal / A whole experiment went wrong | `git switch main` + `git branch -D <branch>` |

Practica sin riesgo en [Learn Git Branching](https://learngitbranching.js.org) (MIT).
Practise without risk at [Learn Git Branching](https://learngitbranching.js.org) (MIT).
