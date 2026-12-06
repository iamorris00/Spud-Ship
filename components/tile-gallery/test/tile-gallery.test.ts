// Contracts: the spec is validated before anything renders, the HTML shows true facies names with a text mark
// (not only colour), the first query is the open one, bars are clamped, and the tab keys walk the queries.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { barPercent, fmt, nextTab, sameFacies, validateSpec, type TileSpec } from '../src/core.ts';
import { renderTileGallery, type TileLabels } from '../src/render.ts';

const PNG = 'data:image/png;base64,iVBORw0KGgo=';
const tile = (label: number, extra = {}) => ({ img: PNG, label, mix: label === 0 ? [0.9, 0.1] : [0.2, 0.8], ...extra });
const spec = (): TileSpec => ({
	id: 't',
	classes: [
		{ id: 0, color: '#112233' },
		{ id: 1, color: '#aabbcc' },
	],
	queries: [
		{ id: 'q0', facies: 0, precision_at_5: 0.8, chance: 0.4, query: tile(0, { inline: 110 }), neighbours: [tile(0, { sim: 0.91, inline: 5 }), tile(1, { sim: 0.88, inline: 9 })] },
		{ id: 'q1', facies: 1, query: tile(1), neighbours: [tile(1, { sim: 0.7 })] },
	],
	chart: {
		categories: [0, 1, 'all'],
		series: [
			{ id: 'k1', values: [0.5, null, 0.25] },
			{ id: 'unet', values: [0.9, 0, 0.45], ref: true },
		],
	},
});
const labels: TileLabels = {
	classes: ['Layered <A>', 'Chaotic'],
	tabs: 'Pick a query',
	query: 'Query',
	neighbours: 'Most similar',
	inline: 'inline {n}',
	similarity: 'similarity {s}',
	same: 'same facies',
	different: 'different facies',
	mixTitle: 'Facies mix',
	legend: 'Facies',
	precision: '{p}% of answers match; random {c}%.',
	alt: 'Tile {n}, mostly {facies}',
	tileSize: 'Tile size note',
	chartTitle: 'Score per facies',
	chartNote: 'Chart note',
	all: 'All',
	series: { k1: '1 tile', unet: 'U-Net' },
};

test('validateSpec accepts the contract and rejects bad shapes', () => {
	assert.doesNotThrow(() => validateSpec(spec()));
	const bad = (mutate: (s: TileSpec) => void, re: RegExp) => {
		const s = spec();
		mutate(s);
		assert.throws(() => validateSpec(s), re);
	};
	bad((s) => (s.queries[0].query.img = 'https://example.com/x.png'), /img must be/);
	bad((s) => (s.queries[0].query.img = 'javascript:alert(1)'), /img must be/);
	bad((s) => (s.queries[0].neighbours[0].label = 2), /label out of range/);
	bad((s) => (s.queries[0].query.mix = [1]), /mix must hold 2/);
	bad((s) => (s.classes[0].color = 'red'), /#rrggbb/);
	bad((s) => (s.queries = []), /queries missing/);
	bad((s) => (s.chart!.series[0].values = [1]), /expected 3 values/);
	assert.doesNotThrow(() => validateSpec({ ...spec(), chart: undefined }), 'the chart is optional');
});

test('renders names, same/different marks and the precision line; escapes text', () => {
	const html = renderTileGallery(spec(), labels);
	assert.match(html, /Layered &#60;A&#62;/, 'class names are escaped');
	assert.doesNotMatch(html, /<A>/);
	assert.match(html, /✓ same facies/);
	assert.match(html, /✗ different facies/);
	assert.match(html, /80% of answers match; random 40%\./);
	assert.match(html, /similarity 0\.91/);
	assert.match(html, /inline 110/);
	assert.match(html, /alt="Tile 5, mostly Layered &#60;A&#62;"/);
});

test('the first query is open and the picker is a tablist', () => {
	const html = renderTileGallery(spec(), labels);
	assert.match(html, /role="tablist"/);
	assert.match(html, /id="tg-t0"[^>]*aria-selected="true"[^>]*tabindex="0"/);
	assert.match(html, /id="tg-t1"[^>]*aria-selected="false"[^>]*tabindex="-1"/);
	assert.equal((html.match(/role="tabpanel"/g) ?? []).length, 2);
	assert.doesNotMatch(html, /<div class="tg-panel"[^>]*hidden/, 'panels are only hidden by the script, so no-JS readers see them all');
});

test('chart: one bar per series and category, clamped, null shown as a dash', () => {
	const html = renderTileGallery(spec(), labels);
	assert.equal((html.match(/class="tg-bar tg-bar--s/g) ?? []).length, 6);
	assert.match(html, /tg-bar--ref/);
	assert.match(html, /width:50%/);
	assert.match(html, /<span class="tg-bar-val">–<\/span>/);
	assert.match(html, />All</);
	assert.doesNotMatch(renderTileGallery({ ...spec(), chart: undefined }, labels), /tg-chart/);
	assert.equal(barPercent(1.7), 100);
	assert.equal(barPercent(-0.2), 0);
	assert.equal(barPercent(null), 0);
	assert.equal(barPercent(0.1234), 12.3);
	assert.equal(fmt(0.456), '0.46');
	assert.equal(fmt(null), '–');
});

test('sameFacies compares the true facies of the tiles', () => {
	const s = spec();
	assert.equal(sameFacies(s.queries[0], s.queries[0].neighbours[0]), true);
	assert.equal(sameFacies(s.queries[0], s.queries[0].neighbours[1]), false);
});

test('tab keys walk the queries and wrap', () => {
	assert.equal(nextTab('ArrowRight', 2, 3), 0);
	assert.equal(nextTab('ArrowLeft', 0, 3), 2);
	assert.equal(nextTab('Home', 2, 3), 0);
	assert.equal(nextTab('End', 0, 3), 2);
	for (const k of ['Tab', 'Enter', ' ', 'a']) assert.equal(nextTab(k, 1, 3), null);
	assert.equal(nextTab('ArrowRight', 0, 0), null);
});
