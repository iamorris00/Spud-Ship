// Contract for the additive options: categories (class names, fixed colours, legend), compare
// (mismatch or numeric difference against a second matrix) and initial (profiles drawn on load).
// A file without these options must validate and render exactly as before.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
	agreement,
	axisMap,
	compareRows,
	parseColor,
	pixelCells,
	renderCategories,
	renderPixels,
	validateWaterfall,
	validCategories,
	zRange,
	type Category,
	type RGB,
	type WaterfallJson,
} from '../src/core.ts';

const base = (values: Array<Array<number | null>>): WaterfallJson => ({
	title: 'test',
	x: { label: 'Crossline', unit: 'index', values: values[0].map((_, j) => j) },
	y: { label: 'Time', unit: 'ms', values: values.map((_, i) => 4 * i), direction: 'down' },
	z: { label: 'Facies', unit: '', values },
	colormap: 'thermal',
	provenance: { synthetic: true, note: '', licence: 'CC0-1.0' },
});

const CATS: Category[] = [
	{ value: 0, name: 'Basement / other', color: '#7f7f7f' },
	{ value: 1, name: 'Slope mudstone A', color: '#56b4e9' },
	{ value: 2, name: 'Mass transport deposit', color: '#d55e00' },
];

test('categories: validated, every class value must be listed, colours are #rrggbb', () => {
	const truth = [
		[0, 1, 1],
		[2, null, 1],
	];
	assert.deepEqual(validateWaterfall({ ...base(truth), categories: CATS }), []);
	assert.ok(validCategories(CATS));
	assert.equal(validCategories([]), false, 'empty list');
	assert.equal(validCategories([CATS[0], { ...CATS[1], value: 0 }]), false, 'duplicate value');
	assert.equal(validCategories([{ ...CATS[0], color: 'red' }]), false, 'colour must be #rrggbb');
	assert.deepEqual(validateWaterfall({ ...base(truth), categories: [{ ...CATS[0], color: 'red' }] }), ['categories']);
	assert.deepEqual(validateWaterfall({ ...base([[0, 7]]), categories: CATS }), ['z-not-category'], 'a class with no name is an error, not a wrong colour');
});

test('categorical pixels: the majority class, never an average; gaps stay transparent', () => {
	const colors = new Map<number, RGB>(CATS.map((c) => [c.value, parseColor(c.color) as RGB]));
	// 1:1: each cell its own colour, the null cell transparent
	const rows = [
		[0, 2],
		[null, 1],
	];
	const x = axisMap([0, 1], false);
	const y = axisMap([0, 1], false);
	const px = renderCategories(rows, pixelCells(x.edges, 2), pixelCells(y.edges, 2), colors);
	assert.deepEqual(Array.from(px.slice(0, 4)), [127, 127, 127, 255]);
	assert.deepEqual(Array.from(px.slice(4, 8)), [213, 94, 0, 255]);
	assert.equal(px[8 + 3], 0, 'gap cell is transparent');
	// three cells in one pixel: 0, 2, 2 -> class 2 (a mean would give 1.33, i.e. a class that is not there)
	const maj = renderCategories([[0, 2, 2]], [[0, 2]], [[0, 0]], colors);
	assert.deepEqual(Array.from(maj), [213, 94, 0, 255]);
	// tie: 0, 1 -> the higher value (in a mismatch image, "differ" wins a half-and-half pixel)
	const tie = renderCategories([[0, 1]], [[0, 1]], [[0, 0]], colors);
	assert.deepEqual(Array.from(tie), [86, 180, 233, 255]);
	// one gap among real classes: still a gap
	const gap = renderCategories([[0, null, 0]], [[0, 2]], [[0, 0]], colors);
	assert.equal(gap[3], 0);
});

test('compare "mismatch": 0 agree / 1 differ, gaps excluded from the agreement share', () => {
	const pred = [
		[0, 1, 1],
		[2, 2, null],
	];
	const truth = [
		[0, 1, 2],
		[2, 1, 1],
	];
	assert.deepEqual(compareRows(pred, truth, 'mismatch'), [
		[0, 0, 1],
		[0, 1, null],
	]);
	assert.deepEqual(agreement(pred, truth), { agree: 3, total: 5 }, 'the gap cell is not counted as a disagreement');
	const data: WaterfallJson = { ...base(pred), categories: CATS, compare: { mode: 'mismatch', label: 'Interpreted facies', values: truth } };
	assert.deepEqual(validateWaterfall(data), []);
	assert.deepEqual(validateWaterfall({ ...data, compare: { ...data.compare!, values: truth.slice(0, 1) } }), ['compare-shape']);
	assert.deepEqual(validateWaterfall({ ...data, compare: { ...data.compare!, values: [[0, 1, 9], [2, 1, 1]] } }), ['compare-not-category']);
	assert.deepEqual(validateWaterfall({ ...data, compare: { ...data.compare!, mode: 'ratio' as never } }), ['compare-mode']);
});

test('compare "difference": z minus the reference on a diverging map centred on 0', () => {
	const model = [
		[20, 25],
		[30, null],
	];
	const obs = [
		[22, 25],
		[24, 31],
	];
	const d = compareRows(model, obs, 'difference');
	assert.deepEqual(d, [
		[-2, 0],
		[6, null],
	]);
	assert.deepEqual(zRange(d, 'diverging'), [-6, 6], 'symmetric about 0, so white means "no difference"');
	// 0 difference paints the centre of the diverging map (#f7f7f7, within one step of the 256-colour table)
	const px = Array.from(renderPixels([[0]], [[0, 0]], [[0, 0]], 'diverging', [-6, 6]));
	assert.ok(px.slice(0, 3).every((c) => Math.abs(c - 247) <= 2) && px[3] === 255, `near white: ${px}`);
	const data: WaterfallJson = { ...base(model), z: { label: 'T', unit: '°C', values: model }, compare: { mode: 'difference', label: 'Observed', values: obs } };
	assert.deepEqual(validateWaterfall(data), []);
});

test('initial: finite axis values or the file is refused', () => {
	const data = base([[0, 1]]);
	assert.deepEqual(validateWaterfall({ ...data, initial: { x: 1, y: 0 } }), []);
	assert.deepEqual(validateWaterfall({ ...data, initial: { x: 1 } }), [], 'one axis is enough');
	assert.deepEqual(validateWaterfall({ ...data, initial: { x: Number.NaN } }), ['initial']);
	assert.deepEqual(validateWaterfall({ ...data, initial: { y: 'top' as never } }), ['initial']);
});

test('range: explicit colour limits clip outliers to the end colours', () => {
	const data = base([[0, 500]]);
	assert.deepEqual(validateWaterfall({ ...data, range: [-60, 60] }), []);
	assert.deepEqual(validateWaterfall({ ...data, range: [5, 1] }), ['range']);
	assert.deepEqual(validateWaterfall({ ...data, range: [0, Number.NaN] }), ['range']);
	assert.deepEqual(validateWaterfall({ ...data, range: [1] as never }), ['range']);
	// a value beyond the limit paints the same colour as the limit itself (full colour, not hidden)
	const at = (v: number) => Array.from(renderPixels([[v]], [[0, 0]], [[0, 0]], 'diverging', [-60, 60]));
	assert.deepEqual(at(-200), at(-60));
	assert.deepEqual(at(500), at(60));
});

test('files without the new options validate as before', () => {
	const data = base([[0.5, 1.5]]);
	assert.equal('categories' in data || 'compare' in data || 'initial' in data || 'range' in data, false);
	assert.deepEqual(validateWaterfall(data), []);
});

test('parseColor reads hex and computed rgb()', () => {
	assert.deepEqual(parseColor('#c62828'), [198, 40, 40]);
	assert.deepEqual(parseColor('rgb(53, 56, 65)'), [53, 56, 65]);
	assert.deepEqual(parseColor('rgba(1, 2, 3, 0.5)'), [1, 2, 3]);
	assert.equal(parseColor('var(--x)'), null);
});
