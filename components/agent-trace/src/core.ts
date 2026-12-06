// Agent trace: a tool-using agent's run as an ordered step list. Pure functions only (no DOM), so the site can render
// it at build time and the tests run in Node. Contract in ../README.md.

export type StepKind = 'question' | 'narration' | 'draft' | 'tool' | 'answer';
export type StepStatus = 'ok' | 'caught';

export interface TraceStep {
	kind: StepKind;
	/** question, narration, draft, answer */
	text?: string;
	/** tool: the call as it ran, e.g. `verify_events([...])` */
	call?: string;
	/** tool: the real output, one string per line */
	result?: string[];
	/** tool: `caught` when the check rejected the agent's draft */
	status?: StepStatus;
}

export interface Trace {
	title: string;
	source?: { name?: string; licence?: string; url?: string; attribution?: string };
	steps: TraceStep[];
}

export interface TraceLabels {
	question: string;
	narration: string;
	draft: string;
	tool: string;
	result: string;
	answer: string;
	ok: string;
	caught: string;
	/** "{tools} tool calls, all executed; {caught} drafts caught by a check" */
	summary: string;
	steps: string;
}

const KINDS: StepKind[] = ['question', 'narration', 'draft', 'tool', 'answer'];

/** Problems with a trace, as messages; empty when it follows the contract. */
export function validateTrace(trace: unknown): string[] {
	const errs: string[] = [];
	const t = trace as Partial<Trace> | null;
	if (!t || typeof t !== 'object') return ['trace is not an object'];
	if (typeof t.title !== 'string') errs.push('title missing');
	if (!Array.isArray(t.steps) || t.steps.length === 0) return [...errs, 'steps missing or empty'];
	t.steps.forEach((s, i) => {
		if (!KINDS.includes(s?.kind as StepKind)) errs.push(`step ${i + 1}: unknown kind ${String(s?.kind)}`);
		else if (s.kind === 'tool') {
			if (typeof s.call !== 'string' || !s.call) errs.push(`step ${i + 1}: tool step without call`);
			if (!Array.isArray(s.result)) errs.push(`step ${i + 1}: tool step without result`);
			if (s.status !== undefined && s.status !== 'ok' && s.status !== 'caught')
				errs.push(`step ${i + 1}: status must be ok or caught`);
		} else if (typeof s.text !== 'string' || !s.text) errs.push(`step ${i + 1}: ${s.kind} step without text`);
	});
	return errs;
}

export function summarize(trace: Trace): { tools: number; caught: number } {
	const tools = trace.steps.filter((s) => s.kind === 'tool');
	return { tools: tools.length, caught: tools.filter((s) => s.status === 'caught').length };
}

export function escapeHtml(s: string): string {
	return s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!);
}

function fill(template: string, values: Record<string, string | number>): string {
	return template.replace(/\{(\w+)\}/g, (m, k) => (k in values ? String(values[k]) : m));
}

/** The trace as HTML: a summary line and an ordered list, one item per step. Every string is escaped. */
export function renderTrace(trace: Trace, labels: TraceLabels): string {
	const errs = validateTrace(trace);
	if (errs.length) throw new Error(`agent trace: ${errs.join('; ')}`);
	const { tools, caught } = summarize(trace);
	const items = trace.steps.map((s, i) => {
		const n = `<span class="at-n" aria-hidden="true">${i + 1}</span>`;
		if (s.kind === 'tool') {
			const status = s.status ?? 'ok';
			return (
				`<li class="at-step at-tool at-${status}">${n}<div class="at-body">` +
				`<p class="at-kind">${escapeHtml(labels.tool)}` +
				`<span class="at-status at-status-${status}">${escapeHtml(status === 'caught' ? labels.caught : labels.ok)}</span></p>` +
				`<code class="at-call">${escapeHtml(s.call!)}</code>` +
				`<p class="at-sub">${escapeHtml(labels.result)}</p>` +
				`<pre class="at-result">${s.result!.map(escapeHtml).join('\n')}</pre></div></li>`
			);
		}
		return (
			`<li class="at-step at-${s.kind}">${n}<div class="at-body">` +
			`<p class="at-kind">${escapeHtml(labels[s.kind])}</p><p class="at-text">${escapeHtml(s.text!)}</p></div></li>`
		);
	});
	return (
		`<div class="at"><p class="at-title">${escapeHtml(trace.title)}</p>` +
		`<p class="at-summary">${escapeHtml(fill(labels.summary, { tools, caught }))}</p>` +
		`<ol class="at-steps" aria-label="${escapeHtml(labels.steps)}">${items.join('')}</ol></div>`
	);
}
