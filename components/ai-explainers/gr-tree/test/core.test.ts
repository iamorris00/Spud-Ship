// GR tree: the data contract (real FORCE 2020 rows, small, attributed), purity, the tree's pick and the forest.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, statSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { accuracy, bestCut, forestAccuracy, gini, growForest, leaves, purity, shaleVotes, split, validateTreeData, type Row, type TreeData } from '../src/core.ts';

const file = fileURLToPath(new URL('../../../../site/public/data/ai/gr_tree.json', import.meta.url));
const data = JSON.parse(readFileSync(file, 'utf8')) as TreeData;

test('gr_tree.json: real FORCE 2020 rows, under 300 KB, attributed, new well held out', () => {
	assert.ok(statSync(file).size < 300 * 1024);
	assert.ok(validateTreeData(data));
	assert.ok(data.dataset.attribution.includes('10.5281/zenodo.4351156'));
	assert.ok(data.train.every((r) => data.train_wells.includes(r.well)));
	assert.ok(data.new.every((r) => r.well === data.new_well));
	const bad = structuredClone(data);
	bad.train[0].gr = -5;
	assert.equal(validateTreeData(bad), false, 'negative GR is outside physical bounds');
});

test('purity and Gini on hand-made boxes', () => {
	assert.equal(purity({ sand: 9, shale: 1 }), 0.9);
	assert.equal(purity({ sand: 0, shale: 0 }), null);
	assert.equal(gini({ sand: 5, shale: 0 }), 0);
	assert.equal(gini({ sand: 5, shale: 5 }), 0.5);
});

test('the tree picks the cut-off that separates a clean toy set', () => {
	const rows: Row[] = [20, 30, 40, 45].map((gr) => ({ gr, lith: 'sand', well: 'A', md_m: 0 }) as Row).concat([90, 100, 110].map((gr) => ({ gr, lith: 'shale', well: 'A', md_m: 0 }) as Row));
	const cut = bestCut(rows);
	assert.ok(cut > 45 && cut <= 90, `cut ${cut}`);
	const sp = split(rows, cut);
	assert.deepEqual(sp, { left: { sand: 4, shale: 0 }, right: { sand: 0, shale: 3 } });
	assert.deepEqual(leaves(sp), { left: 'sand', right: 'shale' });
	assert.equal(accuracy(rows, cut, leaves(sp)), 1);
});

test('on the real rows the pick sorts well on the training wells, and worse on the new well', () => {
	const cut = bestCut(data.train);
	const lv = leaves(split(data.train, cut));
	const trainAcc = accuracy(data.train, cut, lv);
	const newAcc = accuracy(data.new, cut, lv);
	assert.ok(trainAcc > 0.85, `train ${trainAcc}`);
	assert.ok(newAcc < trainAcc - 0.15, `new well ${newAcc} should be clearly worse (the page says so)`);
	// no other cut-off on the grid is much better by rows sorted (the pick minimizes Gini, not errors)
	const bestByCount = Math.max(...Array.from({ length: 301 }, (_, i) => accuracy(data.train, i / 2, leaves(split(data.train, i / 2)))));
	assert.ok(bestByCount - trainAcc < 0.03);
});

test('the forest: seeded, cut-offs scatter, the vote is split near the cut-off and unanimous far from it', () => {
	const f = growForest(data.train, 100);
	assert.deepEqual(growForest(data.train, 100), f, 'same forest on every load');
	assert.ok(new Set(f.map((t) => t.cut)).size > 3, 'trees disagree on the cut-off');
	assert.equal(shaleVotes(f, 140), 100);
	assert.equal(shaleVotes(f, 5), 0);
	assert.ok(forestAccuracy(f, data.train) > 0.85);
});
