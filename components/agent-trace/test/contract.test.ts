// Contracts: a trace is validated before it is drawn, every string is escaped, each step kind carries its label
// (narration is marked as written for the course), and a check that caught a draft is shown as caught.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { type Trace, type TraceLabels, renderTrace, summarize, validateTrace } from '../src/core.ts';

const labels: TraceLabels = {
	question: 'Question',
	narration: 'Narration (written for the course)',
	draft: 'Agent draft',
	tool: 'Tool call (executed)',
	result: 'Real output',
	answer: 'Answer',
	ok: 'passed',
	caught: 'caught',
	summary: '{tools} tool calls; {caught} caught',
	steps: 'Agent steps',
};

const trace: Trace = {
	title: 'NPT <10 Nov>',
	steps: [
		{ kind: 'question', text: 'What caused the NPT?' },
		{ kind: 'narration', text: 'Find the report.' },
		{ kind: 'tool', call: 'find_reports("11102020")', result: ['a.pdf', 'b.pdf'], status: 'ok' },
		{ kind: 'draft', text: '"20.0 h" & more' },
		{ kind: 'tool', call: 'total_hours_check(x)', result: ['48.0 vs 24.0 -> FAIL'], status: 'caught' },
		{ kind: 'answer', text: '10.0 h' },
	],
};

test('validateTrace accepts the contract and names what is wrong otherwise', () => {
	assert.deepEqual(validateTrace(trace), []);
	assert.deepEqual(validateTrace(null), ['trace is not an object']);
	assert.deepEqual(validateTrace({ title: 'x', steps: [] }), ['steps missing or empty']);
	const bad = validateTrace({
		title: 'x',
		steps: [{ kind: 'thought', text: 'a' }, { kind: 'tool', result: [] }, { kind: 'tool', call: 'f()' },
			{ kind: 'tool', call: 'f()', result: [], status: 'maybe' }, { kind: 'answer' }],
	});
	assert.deepEqual(bad, [
		'step 1: unknown kind thought',
		'step 2: tool step without call',
		'step 3: tool step without result',
		'step 4: status must be ok or caught',
		'step 5: answer step without text',
	]);
	assert.throws(() => renderTrace({ title: 'x', steps: [{ kind: 'answer' }] } as Trace, labels), /answer step without text/);
});

test('renderTrace: one list item per step, in order, with the label of its kind', () => {
	const html = renderTrace(trace, labels);
	const items = html.match(/<li class="at-step at-(\w+)/g)!.map((m) => m.split('at-step at-')[1]);
	assert.deepEqual(items, ['question', 'narration', 'tool', 'draft', 'tool', 'answer']);
	assert.ok(html.includes('Narration (written for the course)'), 'narration is labelled as written for the course');
	assert.equal(html.split('Tool call (executed)').length - 1, 2);
	assert.ok(html.includes('<ol class="at-steps" aria-label="Agent steps">'));
	assert.ok(html.includes('<pre class="at-result">a.pdf\nb.pdf</pre>'), 'tool output keeps its lines');
});

test('renderTrace escapes every string and marks caught checks', () => {
	const html = renderTrace(trace, labels);
	assert.ok(html.includes('NPT &lt;10 Nov&gt;'));
	assert.ok(html.includes('&quot;20.0 h&quot; &amp; more'));
	assert.ok(html.includes('find_reports(&quot;11102020&quot;)'));
	assert.ok(!html.includes('<10 Nov>'));
	assert.ok(html.includes('at-tool at-caught'));
	assert.ok(html.includes('<span class="at-status at-status-caught">caught</span>'));
	assert.ok(html.includes('<span class="at-status at-status-ok">passed</span>'));
	assert.ok(html.includes('<p class="at-summary">2 tool calls; 1 caught</p>'));
	assert.deepEqual(summarize(trace), { tools: 2, caught: 1 });
});

test('the published FORGE traces follow the contract and match each other', () => {
	const read = (lang: string) =>
		JSON.parse(readFileSync(new URL(`../../../site/public/data/frontier/drilling/agent_trace.${lang}.json`, import.meta.url), 'utf8')) as Trace;
	const en = read('en');
	const es = read('es');
	assert.deepEqual(validateTrace(en), []);
	assert.deepEqual(validateTrace(es), []);
	assert.deepEqual(en.steps.map((s) => s.kind), es.steps.map((s) => s.kind));
	// tool calls and their output are real values from the script, identical in both languages
	assert.deepEqual(en.steps.filter((s) => s.kind === 'tool'), es.steps.filter((s) => s.kind === 'tool'));
	assert.ok(summarize(en).caught >= 2, 'both planted mistakes are caught');
});
