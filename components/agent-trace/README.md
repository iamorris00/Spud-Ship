# Agent trace

A tool-using agent's run as an ordered step list: the question, the narration between tool calls, each tool call with its real output, the drafts a check caught, and the answer. TypeScript, pure functions that return an HTML string (no DOM, no runtime dependencies), MIT.
Used by the Frontier AI page on drilling (`site/src/content/docs/frontier/drilling.mdx`).

```ts
import { renderTrace, validateTrace } from './src/index.ts';
import './src/agent-trace.css';
el.innerHTML = renderTrace(traceJson, labels); // throws if validateTrace(traceJson) finds a problem
```

The site renders it at build time (`site/src/components/AgentTrace.astro`), so the whole trace is on the page with no script and is read in order by screen readers and the keyboard (it has no controls).

- **Kinds:** `question` and `answer` (filled number, bold), `narration` (italic, muted), `draft` (an agent draft about to be checked, red rule), `tool` (dashed number, the call in monospace and the output in a box). Every kind carries its label, so the reader always knows which text a program produced and which was written for the course.
- **Status:** a tool step with `status: "caught"` is the check that rejected a draft: red badge and red box. `ok` (the default) gets a green badge.
- **Summary** line above the list: tool-call count and caught count, from `labels.summary` with `{tools}` and `{caught}`.
- **Escaping:** every string in the trace is HTML-escaped; tool output keeps its line breaks and wraps inside the box (never widens the page at 375 px).
- **Theme:** `--at-*` CSS variables default to Starlight's palette (light and dark); stand-alone pages fall back to `prefers-color-scheme`. No motion.

## Input contract (`agent_trace.json`)

```json
{"title": "An agent answers: ...",
 "source"?: {"name", "licence", "url", "attribution"},
 "steps": [
   {"kind": "question" | "narration" | "draft" | "answer", "text": "..."},
   {"kind": "tool", "call": "verify_events([...])", "result": ["line", "..."], "status"?: "ok" | "caught"}
 ]}
```

Rule for authors: the `call` and `result` of a tool step must come from actually running that call (the FORGE trace is written by `site/scripts/frontier_agent_trace.py`). Narration, drafts and answers are labelled as written for the course.

## Labels

`question`, `narration`, `draft`, `tool`, `result`, `answer`, `ok`, `caught`, `summary`, `steps` (accessible name of the list). The site passes them from `/i18n/*.json`, key `trace` (which also holds `source` and `licence` for the wrapper's caption).

Tests: `node --test test/contract.test.ts` (validation messages; one item per step in order with its kind's label; escaping; caught status; the published EN and ES traces share the same tool calls and output) (Node ≥ 22.18, built-in type stripping).
