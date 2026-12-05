// Grounding check: linking claims to evidence, unsupported claims turn red, strings exist in both languages.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { CLAIMS, initial, link, noSupport, reveal, select, SENTENCES, summary } from '../src/core.ts';

test('every claim and sentence has text in both languages; unsupported claims say why', () => {
	for (const lang of ['en', 'es']) {
		const g = JSON.parse(readFileSync(fileURLToPath(new URL(`../../../../i18n/${lang}.json`, import.meta.url)), 'utf8')).ai.grounding;
		for (const c of CLAIMS) {
			assert.ok(g.claims[c.id]?.text, `${lang} ${c.id}`);
			if (!c.support.length) assert.ok(g.claims[c.id].why, `${lang} ${c.id}.why`);
			for (const s of c.support) assert.ok(SENTENCES.includes(s));
		}
		assert.deepEqual(Object.keys(g.sentences), SENTENCES);
	}
	assert.ok(CLAIMS.some((c) => !c.support.length) && CLAIMS.some((c) => c.support.length), 'both kinds of claim');
});

test('a claim needs a claim selected; the right sentence grounds it, a wrong one does not', () => {
	let s = initial();
	assert.equal(link(s, 's3').feedback, 'noClaim');
	s = select(s, 'c1');
	const wrong = link(s, 's2');
	assert.equal(wrong.feedback, 'wrong');
	assert.equal(wrong.state.claims.c1.status, 'open');
	const right = link(wrong.state, 's3');
	assert.equal(right.feedback, 'grounded');
	assert.deepEqual(right.state.claims.c1, { status: 'grounded', sentence: 's3', attempts: 2 });
	assert.equal(link(right.state, 's1').feedback, 'done', 'a settled claim does not change');
});

test('"no sentence supports this" turns an unsupported claim red, and is refused for a supported one', () => {
	let s = select(initial(), 'c2');
	const r1 = noSupport(s);
	assert.equal(r1.feedback, 'hasSupport');
	assert.equal(r1.state.claims.c2.status, 'open');
	s = select(r1.state, 'c4');
	const r2 = noSupport(s);
	assert.equal(r2.feedback, 'ungrounded');
	assert.equal(r2.state.claims.c4.status, 'ungrounded');
	const near = link(select(initial(), 'c4'), 's8');
	assert.equal(near.feedback, 'wrong', 'the mud-weight sentence shares words but contradicts the claim');
});

test('reveal settles every claim; the summary counts them', () => {
	const s = reveal(initial());
	const n = summary(s);
	assert.equal(n.o, 0);
	assert.equal(n.u, CLAIMS.filter((c) => !c.support.length).length);
	assert.equal(n.g + n.u, CLAIMS.length);
});
