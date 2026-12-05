// Toggle state: Random <-> By-well picks the right scenario, and by-well holds out whole wells.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { assignRows, initialState, scenarioKey, toggleDepth, toggleMode, type SplitResults } from '../src/core.ts';

test('toggle moves between scenarios and by-well never splits a well', () => {
	let s = initialState();
	assert.equal(scenarioKey(s), 'random');
	s = toggleMode(s);
	assert.equal(scenarioKey(s), 'by_well');
	s = toggleDepth(s);
	assert.equal(scenarioKey(s), 'by_well_depth');
	s = toggleMode(s);
	assert.equal(scenarioKey(s), 'random_depth');
	assert.equal(scenarioKey(toggleMode(toggleMode(s))), 'random_depth', 'two toggles return to the start');

	const strip = Array.from({ length: 40 }, () => 0);
	const r = {
		wells: ['A', 'B', 'C', 'D', 'E'].map((name) => ({ name, strip })),
		by_well_folds: [['B'], ['A'], ['C'], ['D'], ['E']],
	} as unknown as SplitResults;

	const byWell = assignRows(r, 'byWell', 0);
	assert.deepEqual(
		byWell.map((col) => new Set(col).size),
		[1, 1, 1, 1, 1],
		'each well is all train or all test',
	);
	assert.deepEqual(byWell.map((col) => col[0]), [false, true, false, false, false]);

	const random = assignRows(r, 'random', 0);
	assert.deepEqual(random, assignRows(r, 'random', 0), 'seeded: same split on every load');
	assert.ok(random.filter((col) => new Set(col).size === 2).length >= 4, 'random puts train and test rows in the same well');
});
