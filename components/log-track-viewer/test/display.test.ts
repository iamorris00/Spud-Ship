// Display options: categorical tracks, mismatch strip, P10-P90 band, intervals, track groups.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
	assignLanes,
	bandPosition,
	bandStats,
	categoricalBlocks,
	fill,
	intervalSpansForTrack,
	layoutLabels,
	mismatchValues,
	percent,
	resolveDisplay,
	resolveText,
	type LogsJson,
} from '../src/core.ts';

const well = (curves: LogsJson['curves'], depths = [100, 101, 102, 103, 104, 105]): LogsJson => ({
	well: { id: 'w', name: 'W' },
	depth: { reference: 'KB', type: 'MD', unit: 'm', values: depths },
	null_value: -999.25,
	curves,
});

test('text is picked by language, falling back to English', () => {
	assert.equal(resolveText('Shale', 'es'), 'Shale');
	assert.equal(resolveText({ en: 'Shale', es: 'Lutita' }, 'es'), 'Lutita');
	assert.equal(resolveText({ en: 'Shale', es: 'Lutita' }, 'pt'), 'Shale');
	assert.equal(resolveText({ es: 'Lutita' }, 'en'), 'Lutita');
	assert.equal(resolveText(undefined, 'en'), '');
	assert.equal(fill('{n} of {total} ({pct})', { n: 3, total: 10, pct: percent(3, 10) }), '3 of 10 (30.0%)');
	assert.equal(fill('{n} {missing}', { n: 1 }), '1 {missing}');
});

test('categorical blocks: one block per run of a class, nulls are gaps, blocks meet half-way', () => {
	const depths = [100, 101, 102, 103, 104, 105, 106];
	const values = [0, 0, 1, null, 1, -999.25, 3];
	const blocks = categoricalBlocks(depths, values, -999.25);
	assert.deepEqual(
		blocks.map((b) => [b.value, b.top, b.base]),
		[
			[0, 100, 101.5],
			[1, 101.5, 102.5],
			[1, 103.5, 104.5],
			[3, 105.5, 106],
		],
		'the null at 103 and the -999.25 at 105 split the runs and are never a class',
	);
	assert.deepEqual(categoricalBlocks([1, 2], [null, null]), []);
});

test('mismatch strip compares truth and prediction sample by sample', () => {
	assert.deepEqual(mismatchValues([0, 1, 2, null, 3], [0, 2, 2, 1, -999.25], -999.25), [0, 1, 0, null, null]);
});

test('band: inside, below and above P10-P90 are counted; missing samples are not', () => {
	assert.equal(bandPosition(2.3, 2.2, 2.4), 0);
	assert.equal(bandPosition(2.2, 2.2, 2.4), 0, 'the edge counts as inside');
	assert.equal(bandPosition(2.1, 2.2, 2.4), -1);
	assert.equal(bandPosition(2.5, 2.2, 2.4), 1);
	assert.equal(bandPosition(2.5, 2.4, 2.2), 1, 'low and high may be swapped');
	assert.equal(bandPosition(null, 2.2, 2.4), null);
	assert.equal(bandPosition(-999.25, 2.2, 2.4, -999.25), null);
	const s = bandStats([2.3, 2.1, 2.5, null, 2.3], [2.2, 2.2, 2.2, 2.2, null], [2.4, 2.4, 2.4, 2.4, 2.4]);
	assert.deepEqual(s, { n: 3, inside: 1, below: 1, above: 1, outside: 2 });
});

test('display block: tracks resolve by kind; tracks naming a missing curve are dropped', () => {
	const data = well([
		{ mnemonic: 'GR', unit: 'gAPI', values: [50, 60, 70, 80, 90, 100] },
		{ mnemonic: 'TBIT10', unit: 'ohm.m', values: [1, 10, 1950, 1950, 100, 10] },
		{ mnemonic: 'LITH_TRUE', unit: 'class', values: [0, 0, 1, 1, 0, 0] },
		{ mnemonic: 'LITH_PRED', unit: 'class', values: [0, 1, 1, 1, 0, 0] },
		{ mnemonic: 'RHOB', unit: 'g/cm3', values: [2.3, 2.1, 2.5, 2.3, 2.3, 2.3] },
		{ mnemonic: 'RHOB_P10', unit: 'g/cm3', values: [2.2, 2.2, 2.2, 2.2, 2.2, 2.2] },
		{ mnemonic: 'RHOB_P50', unit: 'g/cm3', values: [2.3, 2.3, 2.3, 2.3, 2.3, 2.3] },
		{ mnemonic: 'RHOB_P90', unit: 'g/cm3', values: [2.4, 2.4, 2.4, 2.4, 2.4, 2.4] },
	]);
	const r = resolveDisplay(
		data,
		{
			classes: { lith: [{ value: 0, name: { en: 'Shale', es: 'Lutita' }, color: '#7d8c7a' }, { value: 1, name: { en: 'Sandstone', es: 'Arenisca' }, color: '#e3c04a' }] },
			groups: [{ id: 'more', label: { en: 'More', es: 'Más' } }],
			tracks: [
				{ curves: ['GR'] },
				{ curves: [{ mnemonic: 'TBIT10', color: 'res' }], refLines: [{ value: 1950, label: { en: 'ceiling', es: 'techo' } }] },
				{ type: 'categorical', curve: 'LITH_TRUE', classes: 'lith', title: { en: 'True', es: 'Real' } },
				{ type: 'categorical', curve: 'NOPE', classes: 'lith' },
				{ type: 'mismatch', curves: ['LITH_TRUE', 'LITH_PRED'] },
				{ type: 'band', low: 'RHOB_P10', high: 'RHOB_P90', mid: 'RHOB_P50', measured: 'RHOB', left: 1.4, right: 3.0, width: 3 },
				{ type: 'intervals', width: 2 },
				{ curves: ['NOPE'] },
				{ curves: ['GR'], group: 'more' },
			],
		},
		'es',
	);
	assert.deepEqual(
		r.tracks.map((t) => t.kind),
		['curves', 'curves', 'categorical', 'mismatch', 'band', 'intervals', 'curves'],
	);
	assert.equal(r.tracks[1].curves[0].scale, 'log', 'a style object keeps the automatic scale it does not override');
	assert.deepEqual(r.tracks[1].refLines, [{ value: 1950, label: 'techo' }]);
	assert.equal(r.tracks[2].title, 'Real');
	assert.deepEqual(r.tracks[2].classes?.map((c) => c.name), ['Lutita', 'Arenisca']);
	const band = r.tracks[4];
	assert.equal(band.width, 3);
	assert.equal(band.band?.style.left, 1.4);
	assert.deepEqual(band.curves.map((c) => [c.mnemonic, !!c.dashed, c.left]), [
		['RHOB_P50', true, 1.4],
		['RHOB', false, 1.4],
	]);
	assert.deepEqual(r.groups, [{ id: 'more', label: 'Más', visible: false, count: 1 }]);
});

test('without a tracks list the display block keeps the automatic tracks', () => {
	const data = well([
		{ mnemonic: 'RHOB', unit: 'g/cm3', values: [2.3, 2.1, 2.5, 2.3, 2.3, 2.3] },
		{ mnemonic: 'GR', unit: 'gAPI', values: [50, 60, 70, 80, 90, 100] },
	]);
	const r = resolveDisplay(data, { intervals: [{ top: 101, base: 102, label: 'x' }] });
	assert.deepEqual(r.tracks.map((t) => t.curves[0].mnemonic), ['GR', 'RHOB'], 'usual field order');
});

test('intervals shade only the tracks that show their curves, span by span', () => {
	const data = well([
		{ mnemonic: 'GR', unit: 'gAPI', values: [50, 60, 70, 80, 90, 100] },
		{ mnemonic: 'TBIT10', unit: 'ohm.m', values: [1, 10, 1950, 1950, 100, 10] },
	]);
	const r = resolveDisplay(data, {
		tracks: [{ curves: ['GR'] }, { curves: ['TBIT10'] }, { type: 'intervals' }],
		intervals: [
			{ top: 104, base: 101, label: { en: 'Ceiling' }, severity: 'warning', curves: ['TBIT10'], spans: [{ top: 102, base: 103.5 }] },
			{ top: 100, base: 100.5, label: 'Cased hole', severity: 'context' },
			{ top: 104, base: 105, label: 'Bottom flatline', spans: [{ top: 104, base: 105, curve: 'GR' }] },
			{ top: 100, base: 101, severity: 'bogus' as never },
		],
	});
	const [gr, res, lab] = r.tracks;
	const [cased, bogus, ceiling, bottom] = r.intervals;
	assert.deepEqual([cased.label, ceiling.top, ceiling.base], ['Cased hole', 101, 104], 'sorted by top; top/base swapped back');
	assert.equal(bogus.severity, 'warning', 'unknown severities fall back to warning');
	assert.deepEqual(intervalSpansForTrack(ceiling, gr), [], 'not on the GR track');
	assert.deepEqual(intervalSpansForTrack(ceiling, res), [[102, 103.5]], 'only the span, not the envelope');
	assert.deepEqual(intervalSpansForTrack(ceiling, lab), [[101, 104]], 'the label track gets the envelope');
	assert.deepEqual(intervalSpansForTrack(cased, gr), [[100, 100.5]], 'no curve list: every track');
	assert.deepEqual(intervalSpansForTrack(bottom, gr), [[104, 105]]);
	assert.deepEqual(intervalSpansForTrack(bottom, res), [], 'a span for one curve only');
});

test('interval labels never overlap and stay inside the plot', () => {
	const H = 100;
	const heights = [20, 20, 20, 20];
	// four labels wanted at the very bottom (the bottom-of-log flatlines in lab 2.1)
	const y = layoutLabels([95, 96, 97, 98], heights, H);
	for (let i = 1; i < y.length; i++) assert.ok(y[i] >= y[i - 1] + heights[i - 1], `label ${i} below label ${i - 1}`);
	assert.ok(y[0] >= 0 && y[3] + heights[3] <= H, 'inside the plot');
	// labels with room keep their place
	assert.deepEqual(layoutLabels([0, 50], [10, 10], 100), [0, 50]);
});

test('overlapping interval brackets get their own lanes', () => {
	const lanes = assignLanes([
		{ top: 1524, base: 1557 }, // cased hole
		{ top: 1524, base: 3331 }, // TBIT20-90 ceiling
		{ top: 1530, base: 3336 }, // TBIT10 ceiling
		{ top: 1765, base: 1790 }, // ATCO90
		{ top: 3302, base: 3336 }, // bottom flatlines
	]);
	assert.deepEqual(lanes, [0, 1, 2, 0, 0]);
});

test('withDescriptions replaces descriptions by mnemonic and leaves the rest and the input alone', async () => {
	const { withDescriptions } = await import('../src/core.ts');
	const data = { well: {}, depth: { reference: 'KB', type: 'MD', unit: 'm', values: [0, 1] }, curves: [{ mnemonic: 'A', unit: 'x', description: 'one', values: [1, 2] }, { mnemonic: 'B', unit: 'x', description: 'two', values: [1, 2] }] } as never as Parameters<typeof withDescriptions>[0];
	const out = withDescriptions(data, { A: 'uno' });
	assert.equal(out.curves[0].description, 'uno');
	assert.equal(out.curves[1].description, 'two');
	assert.equal(data.curves[0].description, 'one');
});
