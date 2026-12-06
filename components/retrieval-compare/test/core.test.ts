// Contract: the ranked rows and the hit table come straight from the precomputed file; a row is "right"
// only when its clause is an expected one; a file that breaks the contract is reported, not drawn wrongly.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fill, firstHitRank, formatScore, hitTable, isRight, rowsFor, validateRetrievalCompare, type QueryEntry, type RetrievalCompareJson } from '../src/core.ts';

const set = (rows: Array<[string, string, string, number]>) => ({ bm25: rows, dense: rows });
const query: QueryEntry = {
	id: 'co8',
	jurisdiction: 'CO',
	expected: ['Res 59'],
	en: 'In Colombia, what pipe weight?',
	es: 'En Colombia, ¿qué peso?',
	translated: { es: true },
	results: {
		en: {
			off: set([['US 1715#1', 'US 1715', 'US', 0.9], ['Res 59#1', 'Res 59', 'CO', 0.8]]),
			on: set([['Res 59#1', 'Res 59', 'CO', 0.8]]),
		},
		es: { off: set([['Res 59#1', 'Res 59', 'CO', 0.85]]), on: set([['Res 59#1', 'Res 59', 'CO', 0.85]]) },
	},
};
const data: RetrievalCompareJson = {
	retrievers: ['bm25', 'dense'],
	queries: [query],
	hit: {
		en: {
			off: { bm25: { CO: { n: 10, hit3: 6, hit5: 7, top1_wrong_country: 3 }, US: { n: 7, hit3: 7, hit5: 7 } }, dense: { CO: { n: 10, hit3: 9, hit5: 10 } } },
			on: { bm25: { CO: { n: 10, hit3: 6, hit5: 7 } }, dense: { CO: { n: 10, hit3: 9, hit5: 10 } } },
		},
		es: { off: { bm25: { CO: { n: 10, hit3: 8, hit5: 9 } }, dense: { CO: { n: 10, hit3: 9, hit5: 10 } } }, on: { bm25: {}, dense: {} } },
	},
};

test('a well-formed file validates', () => {
	assert.deepEqual(validateRetrievalCompare(data), []);
});

test('broken files report codes instead of drawing', () => {
	assert.deepEqual(validateRetrievalCompare({ ...data, retrievers: [] }), ['retrievers']);
	assert.deepEqual(validateRetrievalCompare({ ...data, queries: [] }), ['queries']);
	const bad = { ...data, queries: [{ ...query, results: { ...query.results, en: { ...query.results.en, off: { bm25: [['x', 'y', 'US']] } } } }] } as unknown as RetrievalCompareJson;
	assert.ok(validateRetrievalCompare(bad).includes('results:co8:en:off:bm25'));
	assert.ok(validateRetrievalCompare({ ...data, hit: { en: {}, es: {} } } as unknown as RetrievalCompareJson).includes('hit'));
});

test('rows follow the language and the filter switch', () => {
	assert.equal(rowsFor(data, 'co8', 'en', false, 'bm25').length, 2);
	assert.equal(rowsFor(data, 'co8', 'en', true, 'bm25').length, 1);
	assert.equal(rowsFor(data, 'co8', 'es', false, 'dense')[0][3], 0.85);
	assert.deepEqual(rowsFor(data, 'nope', 'en', false, 'bm25'), []);
});

test('the right clause is the expected one, whichever its rank', () => {
	const rows = rowsFor(data, 'co8', 'en', false, 'bm25');
	assert.equal(isRight(rows[0], query), false);
	assert.equal(isRight(rows[1], query), true);
	assert.equal(firstHitRank(rows, query), 2);
	assert.equal(firstHitRank([rows[0]], query), null);
});

test('hit table keeps the country order, fills missing cells with zero and totals them', () => {
	const rows = hitTable(data, 'en', false, ['US', 'NO', 'CO']);
	assert.deepEqual(rows.map((r) => r.retriever), ['bm25', 'dense']);
	assert.deepEqual(rows[0].cells.CO, { n: 10, hit3: 6, hit5: 7, top1_wrong_country: 3 });
	assert.deepEqual(rows[0].cells.NO, { n: 0, hit3: 0, hit5: 0, top1_wrong_country: 0 });
	assert.deepEqual(rows[0].total, { n: 17, hit3: 13, hit5: 14, top1_wrong_country: 3 });
	assert.equal(hitTable(data, 'es', false, ['CO'])[0].cells.CO.hit3, 8);
});

test('scores print at a readable size and templates fill', () => {
	assert.equal(formatScore(0.84321), '0.843');
	assert.equal(formatScore(-0.2), '-0.200');
	assert.equal(formatScore(12.3456), '12.35');
	assert.equal(fill('rank {rank} of {n}', { rank: 2, n: 5 }), 'rank 2 of 5');
	assert.equal(fill('{missing}', {}), '{missing}');
});
