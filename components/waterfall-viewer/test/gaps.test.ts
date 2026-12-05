// Contract: null cells are gaps. They are never coloured, never averaged into a pixel, never hidden
// by downsampling, and profile slices keep them as breaks instead of bridging them.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { axisMap, colSlice, pixelCells, renderPixels, rowSlice, runs, validateWaterfall, zRange, type WaterfallJson } from '../src/core.ts';

test('null cells stay gaps in the image, the colour range and the profiles', () => {
	// 4 depths × 3 times; one null cell, one NaN that slipped through, and a whole null row
	const rows: Array<Array<number | null>> = [
		[20, 21, 22],
		[30, null, 32],
		[null, null, null],
		[50, Number.NaN, 1000],
	];
	const data: WaterfallJson = {
		title: 'test',
		x: { label: 't', unit: 'h', values: [0, 1, 2] },
		y: { label: 'MD', unit: 'm', values: [100, 101, 102, 103], direction: 'down' },
		z: { label: 'T', unit: '°C', values: rows },
		colormap: 'thermal',
		provenance: { synthetic: true, note: '', licence: 'CC0-1.0' },
	};
	assert.deepEqual(validateWaterfall(data), []);
	assert.deepEqual(zRange(rows, 'thermal'), [20, 1000], 'gaps are ignored by the colour range');
	assert.deepEqual(validateWaterfall({ ...data, z: { ...data.z, values: rows.slice(0, 3) } }), ['z-rows']);
	assert.deepEqual(validateWaterfall({ ...data, z: { ...data.z, values: [[null], [null], [null], [null]] }, x: { ...data.x, values: [0] } }), ['z-all-gaps']);

	// 1:1 pixels: exactly the gap cells are transparent
	const x = axisMap(data.x.values, false);
	const y = axisMap(data.y.values, false);
	const alpha = (px: Uint8ClampedArray) => Array.from({ length: px.length / 4 }, (_, k) => px[k * 4 + 3]);
	const full = renderPixels(rows, pixelCells(x.edges, 3), pixelCells(y.edges, 4), 'thermal', [20, 1000]);
	assert.deepEqual(alpha(full), [255, 255, 255, 255, 0, 255, 0, 0, 0, 255, 0, 255]);

	// downsampled to 2 pixel rows: the null row shares a pixel with real data and still shows as a gap
	const half = renderPixels(rows, pixelCells(x.edges, 3), pixelCells(y.edges, 2), 'thermal', [20, 1000]);
	assert.deepEqual(alpha(half), [255, 0, 255, 0, 0, 0], 'a gap is never averaged away');
	// and the real pixel is the mean of real cells only (20 & 30 → 25, near the bottom of the map)
	const mean = renderPixels([[20], [30]], [[0, 0]], [[0, 1]], 'gray', [0, 100]);
	assert.deepEqual(Array.from(mean), [64, 64, 64, 255]);

	// direction "up" flips the image vertically: the first row is drawn at the bottom
	const up = axisMap(data.y.values, true);
	assert.ok(up.frac(100) > up.frac(103));

	// profiles keep gaps as breaks
	assert.deepEqual(rowSlice(rows, 1), [30, null, 32]);
	assert.deepEqual(colSlice(rows, 1), [21, null, null, null]);
	assert.deepEqual(runs(colSlice(rows, 0)), [[0, 1], [3]], 'no line bridges the null row');
	assert.deepEqual(runs(rowSlice(rows, 3)), [[0], [2]], 'NaN is a gap too');
});
