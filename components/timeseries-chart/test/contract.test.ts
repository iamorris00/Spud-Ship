// Contracts: NaN/null samples are gaps that are never bridged (series and forecast fan alike);
// off-bottom bands come from bit depth vs hole depth with a 0.5 ft threshold.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { type ForecastFan, fanPolygons, formatElapsed, formatTime, mean, offBottomBands, onBottomMask, runs, segments, timeTicks } from '../src/core.ts';

test("unit 'mo': month ticks on calendar boundaries and YYYY-MM labels; other units unchanged", () => {
	assert.deepEqual(timeTicks(0, 40, 'mo', 4, '2005-11'), [2, 14, 26, 38]); // yearly step: Jan 2006, 2007, 2008, 2009
	assert.deepEqual(timeTicks(0, 40, 'mo', 8, '2005-11'), [2, 8, 14, 20, 26, 32, 38]); // half-yearly: Jan and Jul
	assert.equal(formatTime(2, 'mo', '2005-11'), '2006-01');
	assert.equal(formatTime(14, 'mo'), '+14');
	assert.equal(formatElapsed(14, 'mo'), '14');
	assert.equal(formatTime(3600, 's'), '+1:00');
});

test('NaN, null and Infinity are gaps: no line or fan band is drawn across them', () => {
	const t = [0, 10, 20, 30, 40, 50, 60, 70];
	const v = [5, 6, Number.NaN, 7, 8, null, Number.POSITIVE_INFINITY, 9];
	assert.deepEqual(runs(v), [[0, 1], [3, 4], [7, 7]]);

	const segs = segments(t, v, (x) => x, (y) => y);
	assert.equal(segs.length, 3, 'one subpath per run');
	// no subpath spans a gap: consecutive points in a subpath are always one sample (10 s) apart
	for (const s of segs) for (let k = 1; k < s.length; k++) assert.equal(s[k][0] - s[k - 1][0], 10);
	assert.deepEqual(segs.map((s) => s.map(([x]) => x)), [[0, 10], [30, 40], [70]]);
	assert.ok(segs.flat(2).every(Number.isFinite), 'no NaN coordinate ever reaches the canvas');

	// the visible-window slice keeps the same rule
	assert.deepEqual(runs(v, 1, 4), [[1, 1], [3, 4]]);
	// averages skip gaps rather than treating them as zero
	assert.equal(mean(v), (5 + 6 + 7 + 8 + 9) / 5);

	// synthetic, labelled forecast fan (lab 5.1 API): a missing bound splits the band
	const fan: ForecastFan = {
		channel: 'synthetic_rate',
		t: [100, 110, 120, 130, 140],
		p10: [1, 2, null, 4, 5],
		p50: [2, 3, 4, 5, 6],
		p90: [3, 4, 5, Number.NaN, 7],
	};
	const polys = fanPolygons(fan, (x) => x, (y) => y);
	assert.equal(polys.length, 2, 'samples 120 (no P10) and 130 (no P90) break the band');
	assert.deepEqual(polys[0], [[100, 3], [110, 4], [110, 2], [100, 1]], 'P90 forward, P10 back');
	assert.deepEqual(polys[1], [[140, 7], [140, 5]]);
	assert.deepEqual(segments(fan.t, fan.p50, (x) => x, (y) => y).length, 1, 'P50 has no gap here');
});

test('on-bottom mask and off-bottom bands follow bit depth >= hole depth - 0.5 ft', () => {
	const t = [0, 10, 20, 30, 40, 50, 60, 70, 80];
	const hole = [1000, 1000.4, 1000.8, 1000.8, 1000.8, 1000.8, 1001, 1001, 1001];
	const bit = [1000, 1000.4, 1000.3, 1000.2, 990, null, 1000.6, 1000.5, 960];
	const mask = onBottomMask(bit, hole);
	// 1000.3 is exactly 0.5 ft above bottom: still on bottom; 1000.2 is 0.6 ft above: off
	assert.deepEqual(mask, [1, 1, 1, 0, 0, null, 1, 1, 0]);
	assert.deepEqual(onBottomMask([999.6], [1000], 0.5), [1], 'threshold is inclusive');
	assert.deepEqual(onBottomMask([999.6], [1000], 0.2), [0], 'threshold is a parameter');

	// a run of off-bottom samples shades up to the next sample; unknown (null) is never shaded;
	// a run that reaches the end stops at the last sample
	assert.deepEqual(offBottomBands(t, mask), [
		{ t0: 30, t1: 50 },
		{ t0: 80, t1: 80 },
	]);
	assert.deepEqual(offBottomBands([0, 10, 20], [0, 0, 0]), [{ t0: 0, t1: 20 }]);
	assert.deepEqual(offBottomBands([0, 10, 20], [1, null, 1]), []);

	// the planted mistake of lab 2.2: ROP averaged over every row vs only while on bottom
	const rop = [30, 40, 50, 0, 0, null, 60, 20, 0];
	assert.equal(mean(rop), 200 / 8);
	assert.equal(mean(rop, mask), 200 / 5);
});
