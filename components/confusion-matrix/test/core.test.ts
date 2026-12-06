import { test } from 'node:test';
import assert from 'node:assert/strict';
import { accuracy, macroRecall, recalls, rowShares, support, validateMatrices, validateMatrix } from '../src/core.ts';

const m = { title: 'A', labels: ['Shale', 'Sand', 'Coal'], counts: [[8, 2, 0], [1, 3, 0], [0, 0, 0]] };

test('validateMatrix accepts a square matrix and rejects broken shapes', () => {
	assert.ok(validateMatrix(m));
	assert.ok(validateMatrices({ matrices: [m, m] }));
	assert.equal(validateMatrices({ matrices: [] }), false, 'at least one matrix');
	assert.equal(validateMatrix({ ...m, counts: [[1, 2], [3, 4]] }), false, 'counts must match the labels');
	assert.equal(validateMatrix({ ...m, counts: [[8, 2, 0], [1, 3, 0], [0, 0, -1]] }), false, 'no negative counts');
	assert.equal(validateMatrix({ ...m, labels: ['Shale', '', 'Coal'] }), false, 'no empty names');
	assert.equal(validateMatrix({ ...m, labels: ['only'], counts: [[1]] }), false, 'two classes at least');
	assert.equal(validateMatrix(null), false);
});

test('rowShares sums to 1 per row and leaves an empty row at 0', () => {
	const s = rowShares(m.counts);
	assert.deepEqual(s[0], [0.8, 0.2, 0]);
	assert.equal(s[1].reduce((a, b) => a + b, 0), 1);
	assert.deepEqual(s[2], [0, 0, 0]);
});

test('recall, support, accuracy and macro recall', () => {
	assert.deepEqual(support(m.counts), [10, 4, 0]);
	assert.deepEqual(recalls(m.counts), [0.8, 0.75, null]);
	assert.equal(accuracy(m.counts), 11 / 14);
	assert.equal(macroRecall(m.counts), (0.8 + 0.75) / 2, 'a class with no rows does not count');
	assert.equal(accuracy([[0, 0], [0, 0]]), 0);
});

test('the published petrophysics matrices match the contract', async () => {
	const { readFileSync, statSync } = await import('node:fs');
	const { fileURLToPath } = await import('node:url');
	const file = fileURLToPath(new URL('../../../site/public/data/frontier/petrophysics/confusion.json', import.meta.url));
	assert.ok(statSync(file).size < 100 * 1024);
	const d = JSON.parse(readFileSync(file, 'utf8'));
	assert.ok(validateMatrices(d));
	assert.equal(d.matrices.length, 2);
	assert.deepEqual(d.matrices[0].labels, d.matrices[1].labels, 'both matrices share the class order');
	assert.equal(support(d.matrices[0].counts).reduce((a, b) => a + b, 0), support(d.matrices[1].counts).reduce((a, b) => a + b, 0), 'same test rows');
});
