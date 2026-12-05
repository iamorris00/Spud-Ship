// Contracts: nulls are gaps (never drawn or bridged); resistivity is log-scaled; units are never blank.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { curvePath, curveStyle, depthsIncreasing, drawableRuns, makeScale, unitLabel } from '../src/core.ts';

test('viewer skips nulls instead of drawing or bridging them', () => {
	const depths = [100, 100.5, 101, 101.5, 102, 102.5, 103];
	// null from the JSON, a raw -999.25 that slipped through, and a NaN
	const values = [50, null, 60, 70, -999.25, Number.NaN, 80];
	const linear = makeScale({ scale: 'linear', left: 0, right: 100 }, -999.25);

	assert.deepEqual(drawableRuns(depths, values, linear), [[0], [2, 3], [6]]);

	const d = curvePath(depths, values, linear, (z) => z, 100);
	assert.equal((d.match(/M/g) ?? []).length, 3, 'one subpath per run, so no line crosses a gap');
	assert.ok(!d.includes('-999'), 'the null value is never turned into a coordinate');
	assert.ok(!d.includes('NaN'));
	const drawnDepths = [...d.matchAll(/[ML]([-\d.]+) ([-\d.]+)/g)].map((m) => Number(m[2]));
	assert.deepEqual(drawnDepths, [100, 101, 101.5, 103], 'only depths with real values are drawn');

	// log scale (resistivity): zero and negative values cannot be placed, so they are gaps too
	const rt = makeScale({ scale: 'log', left: 0.2, right: 2000 }, -999.25);
	assert.deepEqual(drawableRuns(depths, [10, 0, 20, -1, 30, null, 40], rt), [[0], [2], [4], [6]]);
});

test('resistivity units get a log scale; a missing unit is labelled, never blank', () => {
	const curve = (mnemonic: string, unit: string) => ({ mnemonic, unit, values: [1, 10, 100] });
	for (const unit of ['ohm.m', 'ohmm', 'ohm-m', 'OHMM', 'Ohm.M']) {
		assert.equal(curveStyle(curve('TBIT90', unit)).scale, 'log', `${unit} → log`);
		assert.equal(curveStyle(curve('XYZ', unit)).scale, 'log', `${unit} → log even for an unknown mnemonic`);
	}
	assert.equal(curveStyle(curve('TBIT20', 'ohm.m')).color, 'res');
	assert.equal(curveStyle(curve('GR_TMG', 'gAPI')).scale, 'linear');

	assert.equal(unitLabel('', 'no unit'), 'no unit');
	assert.equal(unitLabel('   ', 'sin unidad'), 'sin unidad');
	assert.equal(unitLabel(undefined, 'no unit'), 'no unit');
	assert.equal(unitLabel('g/cm3', 'no unit'), 'g/cm3');
});

test('viewer refuses depths that are not strictly increasing (nulls ignored)', () => {
	assert.equal(depthsIncreasing([100, 101, 102]), true);
	assert.equal(depthsIncreasing([100, null as unknown as number, 102]), true);
	assert.equal(depthsIncreasing([100, 102, 101]), false, 'unsorted');
	assert.equal(depthsIncreasing([100, 101, 101]), false, 'repeated');
	assert.equal(depthsIncreasing([102, 101, 100]), false, 'decreasing');
});
