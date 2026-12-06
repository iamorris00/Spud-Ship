// Optional true-vs-predicted options: wells[].predicted, wells[].error, wells[].label, well_labels, error_figure, classes[].color.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, statSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import {
	hasPredictions,
	initialState,
	mismatches,
	predictedKeys,
	predictedStrip,
	toggleDepth,
	validateResults,
	wellError,
	wellLabel,
	type SplitResults,
} from '../src/core.ts';

const read = (rel: string): SplitResults => JSON.parse(readFileSync(fileURLToPath(new URL(rel, import.meta.url)), 'utf8'));
const FORCE = '../../../site/public/data/force2020/split_results.json';
const FORGE = '../../../site/public/data/forge-rop/split_results.json';

test('files without the new options keep the old layout: numbered wells, no predictions, no error chart', () => {
	const r = read(FORCE);
	assert.ok(validateResults(r));
	assert.equal(hasPredictions(r), false);
	assert.equal(r.well_labels, undefined);
	assert.equal(r.error_figure, undefined);
	assert.deepEqual(r.wells.map((_, i) => wellLabel(r, i)), r.wells.map((_, i) => String(i + 1)));
	assert.ok(r.classes.every((c) => c.color === undefined), 'palette comes from the CSS');
});

test('well_labels "name" shows the label, else the name', () => {
	const r = read(FORCE);
	r.well_labels = 'name';
	assert.ok(validateResults(r));
	assert.equal(wellLabel(r, 0), r.wells[0].name);
	r.wells[0].label = 'W1';
	assert.equal(wellLabel(r, 0), 'W1');
	r.well_labels = 'index';
	assert.equal(wellLabel(r, 0), '1');
	(r as unknown as { well_labels: string }).well_labels = 'names';
	assert.equal(validateResults(r), false, 'unknown well_labels value is rejected');
});

test('lab 3.1 file carries true and predicted strips and stand errors for every held-out well', () => {
	const path = fileURLToPath(new URL(FORGE, import.meta.url));
	assert.ok(statSync(path).size < 300 * 1024);
	const r = read(FORGE);
	assert.ok(validateResults(r));
	assert.ok(hasPredictions(r));
	assert.equal(r.well_labels, 'name');
	assert.deepEqual(r.wells.map((w) => w.name), ['16A(78)-32', '16B(78)-32', '56-32', '58-32']);
	assert.deepEqual(r.by_well_folds, r.wells.map((w) => [w.name]), 'leave one well out: every well is held out');
	for (const w of r.wells) {
		for (const k of ['random', 'by_well', 'random_depth', 'by_well_depth'] as const) {
			assert.equal(w.predicted?.[k]?.length, w.strip.length, `${w.name} ${k} strip`);
			assert.equal(typeof w.error?.[k], 'number', `${w.name} ${k} error`);
		}
		const quoted = (w as unknown as { rop: { stand_median_abs_pct_err: number } }).rop.stand_median_abs_pct_err;
		assert.ok(Math.abs(w.error!.by_well! - quoted) <= 0.05, `${w.name}: error matches rop.stand_median_abs_pct_err`);
	}
	// Numbers the lab page, critique and quiz quote (median stand error, %), as the chart prints them (0 decimals).
	const shown = (k: 'random' | 'by_well') => r.wells.map((w) => w.error![k]!.toFixed(0));
	assert.deepEqual(shown('random'), ['11', '6', '10', '13']);
	assert.deepEqual(shown('by_well'), ['140', '52', '52', '418']);
	assert.equal(r.error_figure?.threshold, 30);
	assert.ok(r.classes.every((c) => /^#[0-9a-f]{6}$/i.test(c.color ?? '')));
	// The random split looks right on nearly every block; by well it does not.
	const right = (k: 'random' | 'by_well') => r.wells.map((w) => mismatches(w.strip, w.predicted![k]!).filter((m) => !m).length);
	assert.ok(right('random').every((n, i) => n > right('by_well')[i]));
});

test('depth toggle picks the depth strips and errors, with a fallback when a file has none', () => {
	let s = initialState();
	assert.deepEqual(predictedKeys(s), { random: 'random', byWell: 'by_well' });
	s = toggleDepth(s);
	assert.deepEqual(predictedKeys(s), { random: 'random_depth', byWell: 'by_well_depth' });
	const w = { name: 'A', strip: [0, 1, 2], predicted: { random: [0, 1, 1], by_well: [2, 2, 2] }, error: { random: 5, by_well: 80 } } as unknown as SplitResults['wells'][number];
	assert.deepEqual(predictedStrip(w, 'random_depth'), [0, 1, 1]);
	assert.deepEqual(predictedStrip(w, 'by_well_depth'), [2, 2, 2]);
	assert.equal(wellError(w, 'by_well_depth'), 80);
	assert.deepEqual(mismatches(w.strip, [0, 1, 1]), [false, false, true]);
});

test('predicted strips must match the true strip and the class list; errors must be non-negative', () => {
	const base = read(FORGE);
	const short = structuredClone(base);
	short.wells[0].predicted!.random = short.wells[0].predicted!.random!.slice(1);
	assert.equal(validateResults(short), false, 'length differs from strip');
	const badClass = structuredClone(base);
	badClass.wells[1].predicted!.by_well![0] = 7;
	assert.equal(validateResults(badClass), false, 'class id outside the class list');
	const negative = structuredClone(base);
	negative.wells[2].error!.random = -1;
	assert.equal(validateResults(negative), false, 'negative error');
	const partial = structuredClone(base);
	delete partial.wells[3].predicted;
	assert.ok(validateResults(partial), 'predicted is optional per well');
	assert.equal(hasPredictions(partial), false, 'the predicted layout needs every well');
});

test('i18n split.classNames covers every class name of the lab 3.1 file, in both languages', () => {
	const names = (lang: string): Record<string, string> =>
		JSON.parse(readFileSync(fileURLToPath(new URL(`../../../i18n/${lang}.json`, import.meta.url)), 'utf8')).split.classNames;
	for (const lang of ['en', 'es']) {
		for (const c of read(FORGE).classes) assert.equal(typeof names(lang)[c.name], 'string', `${lang}: ${c.name}`);
	}
	assert.deepEqual(read(FORGE).classes.map((c) => names('es')[c.name]), ['Lento', 'Medio', 'Rápido']);
	assert.deepEqual(read(FORGE).classes.map((c) => names('en')[c.name]), ['Slow', 'Medium', 'Fast'], 'the English page is unchanged');
});
