// Contract: nulls are gaps. The viewer never draws a null, a LAS null value, or a value it cannot place.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { curvePath, drawableRuns, makeScale } from '../src/core.ts';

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
