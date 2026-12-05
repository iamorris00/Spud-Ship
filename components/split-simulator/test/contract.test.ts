// Contract: the published split_results.json has the shape the simulator reads, and stays small.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, statSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { overridesFor, validateResults } from '../src/core.ts';

const file = fileURLToPath(new URL('../../../site/public/data/force2020/split_results.json', import.meta.url));

test('split_results.json matches the contract and is under 300 KB', () => {
	assert.ok(statSync(file).size < 300 * 1024);
	const r = JSON.parse(readFileSync(file, 'utf8'));
	assert.ok(validateResults(r));
	assert.ok(r.wells.length >= 12 && r.wells.length <= 20, '12 to 20 wells');
	assert.equal(new Set(r.by_well_folds.flat()).size, r.wells.length, 'every well is held out exactly once');
	assert.ok(r.dataset.attribution.includes('10.5281/zenodo.4351156'));

	const broken = structuredClone(r);
	broken.scenarios.by_well.mean.accuracy = 1.2;
	assert.equal(validateResults(broken), false, 'scores outside 0..1 are rejected');
	const noFolds = structuredClone(r);
	delete noFolds.scenarios.random_depth;
	assert.equal(validateResults(noFolds), false, 'all four scenarios are required');
});

test('label_overrides are optional and picked by language', () => {
	const r = JSON.parse(readFileSync(file, 'utf8'));
	assert.deepEqual(overridesFor(r, 'en'), {}, 'existing results files have no overrides');
	r.label_overrides = { en: { baselineHint: 'x', bad: 5 }, es: { baselineHint: 'y' } };
	assert.ok(validateResults(r));
	assert.deepEqual(overridesFor(r, 'en-US'), { baselineHint: 'x' });
	assert.deepEqual(overridesFor(r, 'es'), { baselineHint: 'y' });
	assert.deepEqual(overridesFor(r, 'fr'), {});
});
