// Contracts: spans cut a line into marked pieces; the view opens with the first claim selected and its span
// marked; folds never hide a touched line; arrow keys move the selection; the shipped JSON files are valid and
// carry the verdicts their scripts printed.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { type EvidenceDoc, type Span, allClaims, foldSource, lineRoles, segmentLine, step, subset, tally, validate, whereOf } from '../src/core.ts';
import { renderEvidence, renderLineText } from '../src/render.ts';

const load = (name: string): EvidenceDoc =>
	JSON.parse(readFileSync(new URL(`../../../site/public/data/evidence/${name}`, import.meta.url), 'utf8'));

const tiny: EvidenceDoc = {
	id: 'tiny',
	sources: [{ id: 's', label: 'Report', numbered: true, lines: [{ n: 1, text: 'FROM TO' }, { n: 2, text: "Trip in hole to 4,885'" }] }],
	groups: [
		{
			id: 'g',
			label: 'Events',
			claims: [
				{
					id: 'c1',
					head: '20:00–22:30',
					text: { en: 'Trip in to 4,885 ft', es: 'Bajar hasta 4,885 ft' },
					verdict: 'supported',
					reason: 'ok',
					spans: [
						{ source: 's', line: 1, role: 'context' },
						{ source: 's', line: 2, start: 0, end: 22, role: 'quote' },
						{ source: 's', line: 2, start: 16, end: 22, role: 'value' },
					],
				},
				{ id: 'c2', text: 'Fish a cutter <at 4,920 m>', verdict: 'not_in_source', rejected: true, reason: 'not there', spans: [] },
			],
		},
	],
};

test('segmentLine cuts at every span edge; nested roles stack; whole-line spans stay out', () => {
	const spans: Span[] = tiny.groups[0].claims[0].spans.filter((s) => s.line === 2);
	assert.deepEqual(segmentLine("Trip in hole to 4,885'", spans), [
		{ text: 'Trip in hole to ', roles: ['quote'] },
		{ text: "4,885'", roles: ['quote', 'value'] },
	]);
	assert.deepEqual(segmentLine('abcdef', [{ source: 's', line: 1, start: 2, end: 4, role: 'quote' }]), [
		{ text: 'ab', roles: [] },
		{ text: 'cd', roles: ['quote'] },
		{ text: 'ef', roles: [] },
	]);
	assert.deepEqual(segmentLine('abc', [{ source: 's', line: 1, role: 'context' }]), [{ text: 'abc', roles: [] }]);
	assert.deepEqual(lineRoles([{ source: 's', line: 1, role: 'context' }]), ['context']);
	assert.deepEqual(lineRoles(spans), ['cited']);
	assert.equal(renderLineText('a<b', [{ source: 's', line: 1, start: 1, end: 2, role: 'quote' }]), 'a<mark class="ev-m ev-m--quote">&lt;</mark>b');
});

test('opens with the first claim selected and its source span marked; text is escaped', () => {
	const html = renderEvidence(tiny, { lang: 'es' });
	assert.match(html, /data-ev-claim="c1" aria-pressed="true"/);
	assert.match(html, /data-ev-claim="c2" aria-pressed="false"/);
	assert.match(html, /<mark class="ev-m ev-m--quote ev-m--value">4,885'<\/mark>/);
	assert.match(html, /class="ev-line ev-line--context" data-ev-src="s" data-ev-line="1"/);
	assert.match(html, /Bajar hasta 4,885 ft/, 'Spanish text picked');
	assert.match(html, /Fish a cutter &lt;at 4,920 m&gt;/);
	assert.match(html, /class="ev-rejected">Rejected</);
	assert.match(html, /aria-live="polite" data-ev-status>Highlighted in the source: l\.2</);
	// selecting another claim at render time moves the marks
	const html2 = renderEvidence(tiny, { lang: 'en', selected: 'c2' });
	assert.doesNotMatch(html2, /<mark/);
	assert.match(html2, /data-ev-claim="c2" aria-pressed="true"/);
});

test('fold hides only lines no claim touches, keeps one line of context, never folds fewer than 3', () => {
	const lines = Array.from({ length: 10 }, (_, i) => ({ n: i + 1, text: `line ${i + 1}` }));
	const src = { id: 's', label: 'x', fold: true, lines };
	const claims = [{ id: 'c', text: 't', verdict: 'supported' as const, reason: '', spans: [{ source: 's', line: 8, role: 'quote' as const }] }];
	const pieces = foldSource(src, claims);
	assert.deepEqual(pieces.map((p) => (p.kind === 'fold' ? `fold:${p.lines.map((l) => l.n).join(',')}` : p.line.n)), ['fold:1,2,3,4,5,6', 7, 8, 9, 10]);
	assert.equal(foldSource({ ...src, fold: false }, claims).length, 10);
	const short = foldSource({ ...src, lines: lines.slice(5) }, claims); // lines 6-10: run 6 is 1 line, stays
	assert.ok(short.every((p) => p.kind === 'line'));
});

test('arrow keys, Home and End move the selection; other keys do not', () => {
	assert.equal(step('ArrowDown', 0, 3), 1);
	assert.equal(step('ArrowDown', 2, 3), 2);
	assert.equal(step('ArrowUp', 0, 3), 0);
	assert.equal(step('ArrowLeft', 2, 3), 1);
	assert.equal(step('Home', 2, 3), 0);
	assert.equal(step('End', 0, 3), 2);
	assert.equal(step('Tab', 0, 3), null);
	assert.equal(step('Enter', 0, 3), null);
});

test('lab 3.3 data: 5 gold events accepted, the 3 agent events rejected with verify_events reasons', () => {
	const doc = load('lab3-3_ddr_20201110.json');
	assert.deepEqual(validate(doc), []);
	const [gold, agent] = doc.groups;
	assert.deepEqual(tally(gold.claims), { supported: 5, not_in_source: 0, wrong_value: 0, rejected: 0 });
	assert.deepEqual(tally(agent.claims), { supported: 0, not_in_source: 1, wrong_value: 2, rejected: 3 });
	assert.equal(agent.claims[0].checker, 'depth 4885 m is written in ft on l.76');
	assert.match(agent.claims[1].checker ?? '', /^time 22:00-22:30 is not the row at l\.74 \(20:00-22:30\)/);
	assert.equal(whereOf(doc, gold.claims[0], 'en'), 'l.59');
	const src = doc.sources[0];
	assert.equal(src.lines[0].text.trim(), 'TIME BREAKDOWN');
	assert.match(src.lines[src.lines.length - 1].text, /^TOTAL HRS 24\.0/);
	const html = renderEvidence(doc, { lang: 'en' });
	assert.match(html, /data-ev-line="59"><span class="ev-ln">59<\/span><span class="ev-lt"><mark class="ev-m ev-m--quote">Trip in hole to  bottom <\/mark><mark class="ev-m ev-m--quote ev-m--value">4,964'<\/mark>/);
});

test('lab 7.1 data: grounded claims pass check_citations, the agent co8 answer cites the wrong jurisdiction', () => {
	const doc = load('lab7-1_co8.json');
	assert.deepEqual(validate(doc), []);
	const claims = allClaims(doc);
	assert.deepEqual(claims.map((c) => [c.id, c.verdict, !!c.rejected]), [
		['g1', 'supported', false],
		['g2', 'supported', false],
		['u1', 'wrong_value', true],
	]);
	assert.match(claims[2].checker ?? '', /"right_jurisdiction": false, "quote_found": true/);
	const quote = claims[2].spans.find((s) => s.role === 'quote')!;
	const line = doc.sources.find((s) => s.id === quote.source)!.lines.find((l) => l.n === quote.line)!;
	assert.equal(line.text.slice(quote.start, quote.end), 'A pipe weight of at least 15,000 pounds on the plug');
	assert.ok(doc.sources.every((s) => foldSource(s, claims).some((p) => p.kind === 'line')));
});

test('subset keeps the named groups and only the sources they cite; unknown ids throw', () => {
	const doc = load('lab7-1_co8.json');
	const grounded = subset(doc, ['grounded']);
	assert.deepEqual(grounded.groups.map((g) => g.id), ['grounded']);
	assert.deepEqual(grounded.sources.map((s) => s.id), ['Resolucion 40164 de 2026 articulo 59']);
	assert.equal(grounded.id, 'lab7-1-co8-grounded');
	assert.deepEqual(validate(grounded), []);
	const gold = subset(load('lab3-3_ddr_20201110.json'), ['gold']);
	assert.ok(allClaims(gold).every((c) => c.verdict === 'supported'));
	assert.throws(() => subset(doc, ['nope']), /no group nope/);
});
