// Mud pit: approximate token counts and the overflow policy (summarize, cut the biggest file, drop the oldest).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { buildItems, CAPACITY, estimateTokens, fitContext, makeLas, tokensOf, type PitItem } from '../src/core.ts';

const content = {
	lang: 'en' as const,
	message: 'Load data/a-12.las, run QC on every curve and plot GR with its depth reference.',
	agents: '# AGENTS.md\n## Nulls\nLAS nulls become real nulls on read.',
	chatTurns: ['You: Why does the plot start at 1,500 m?', 'Agent: STRT in the LAS is 1,500.0 m.'],
	qcOutput: '{"findings": []}',
};
const items = buildItems(content);
const pick = (...ids: string[]) => ids.map((id) => items.find((i) => i.id === id) as PitItem);

test('token estimate: about 4 characters per token in English prose, more tokens for Spanish and data', () => {
	assert.equal(estimateTokens('abcdefgh', 4), 2);
	assert.equal(estimateTokens('abcdefghi', 4), 3, 'rounds up');
	assert.equal(estimateTokens('', 4), 0);
	assert.equal(estimateTokens('°³', 4), 1, 'counts code points');
	const es = buildItems({ ...content, lang: 'es' });
	assert.ok(tokensOf(es[0]) > tokensOf(items[0]), 'same text costs more tokens at the Spanish rate');
});

test('the synthetic LAS file has 2,000 data lines, the stated nulls and the spike', () => {
	const las = makeLas('A-12', 12);
	const rows = las.data.split('\n');
	assert.equal(rows.length, 2000);
	assert.match(las.header, /NULL\.\s+-999\.2500/);
	const at = (d: number) => rows.find((r) => r.trimStart().startsWith(d.toFixed(4)))!.trim().split(/\s+/);
	assert.equal(at(2315.0)[1], '-999.2500', 'null run at 2,310.5–2,322.0 m');
	assert.equal(at(2451.5)[1], '412.000', 'spike at 2,451.0–2,452.0 m');
	assert.notEqual(at(2400.0)[1], '-999.2500');
	assert.deepEqual(makeLas('A-12', 12), las, 'seeded: same file on every load');
	assert.ok(tokensOf(items.find((i) => i.id === 'lasFile')!) > CAPACITY, 'one file alone overflows the pit');
});

test('small items fit and nothing is lost', () => {
	const r = fitContext(pick('message', 'agents', 'lasHeader', 'qcOutput'));
	assert.equal(r.overflowed, false);
	assert.ok(r.items.every((x) => x.status === 'kept'));
	assert.equal(r.used, r.original);
});

test('a big file is cut in the middle to fit, after the chat is summarized', () => {
	const r = fitContext(pick('message', 'agents', 'chat', 'lasFile'));
	const by = Object.fromEntries(r.items.map((x) => [x.id, x]));
	assert.equal(by.chat.status, 'summarized');
	assert.equal(by.lasFile.status, 'truncated');
	assert.equal(by.message.status, 'kept');
	assert.equal(by.agents.status, 'kept');
	assert.ok(r.used <= CAPACITY);
	const cut = by.lasFile.cut!;
	assert.equal(cut.total, 2000);
	assert.ok(cut.head > 1 && cut.tailFrom > cut.head + 1 && cut.tailFrom <= 2000, 'a gap in the middle');
});

test('when cutting is not enough, the oldest unpinned items are dropped; pinned items never are', () => {
	const r = fitContext(pick('lasHeader', 'message', 'agents', 'offsetFile', 'lasFile'));
	const by = Object.fromEntries(r.items.map((x) => [x.id, x]));
	assert.ok(r.used <= CAPACITY);
	assert.equal(by.lasHeader.status, 'dropped', 'the header, added first, falls out first');
	assert.equal(by.message.status, 'kept');
	assert.equal(by.agents.status, 'kept');
	assert.ok(r.items.some((x) => x.status === 'truncated' || x.status === 'dropped'));
	assert.equal(r.original, r.items.reduce((s, x) => s + x.original, 0));
});
