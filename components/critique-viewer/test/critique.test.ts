// Contracts: a flag inside a mistake's turn + lines finds it, anything else is a free miss;
// the gallery tag filter is multi-select (any selected tag keeps a card).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { type Critique, filterByTags, flag, initialState } from '../src/core.ts';
import { renderCritique } from '../src/render.ts';

const critique: Critique = JSON.parse(readFileSync(new URL('../../../labs/0.1-first-tool/critique.json', import.meta.url), 'utf8'));

test('flagging a line inside m1 (t3, lines 14-15) marks m1 found; lines outside do not', () => {
	// the rendered markup carries the turn + line the click handler passes to flag()
	const html = renderCritique(critique, { lang: 'en' });
	assert.match(html, /data-cv-turn="t3" data-cv-line="14"/);
	assert.equal((html.match(/class="cv-turn /g) ?? []).length, 6, 'one block per turn');

	const s0 = initialState(critique);
	for (const target of [
		{ turn: 't3', line: 13 }, // right turn, line just above
		{ turn: 't3', line: 16 }, // right turn, line just below
		{ turn: 't4', line: 14 }, // right line number, wrong turn
		{ turn: 't3' }, // whole turn: m1 is pinned to lines
		{ turn: 't5' }, // a turn without a planted mistake
	]) {
		const r = flag(s0, critique, target);
		assert.equal(r.outcome, 'miss', JSON.stringify(target));
		assert.equal(r.state, s0, 'a miss costs nothing and changes nothing');
	}

	const hit = flag(s0, critique, { turn: 't3', line: 14 });
	assert.equal(hit.outcome, 'found');
	assert.deepEqual(hit.mistakes.map((m) => m.id), ['m1']);
	assert.equal(hit.state.status.m1, 'found');
	assert.equal(hit.state.status.m2, 'open', 'other mistakes stay hidden');
	assert.equal(flag(hit.state, critique, { turn: 't3', line: 15 }).outcome, 'already');
});

test('gallery tag filter: none selected shows all, otherwise any selected tag keeps a card', () => {
	const cards = [
		{ id: '0.1', tags: ['ENG'] },
		{ id: '3.1', tags: ['CODE', 'STAT'] },
		{ id: '7.1', tags: ['AI'] },
	];
	const ids = (sel: string[]) => filterByTags(cards, sel).map((c) => c.id);
	assert.deepEqual(ids([]), ['0.1', '3.1', '7.1']);
	assert.deepEqual(ids(['ENG']), ['0.1']);
	assert.deepEqual(ids(['STAT', 'AI']), ['3.1', '7.1']);
	assert.deepEqual(ids(['CODE', 'STAT']), ['3.1'], 'a card with two selected tags appears once');
	assert.deepEqual(ids(['ENG', 'CODE', 'STAT', 'AI']), ['0.1', '3.1', '7.1']);
});
