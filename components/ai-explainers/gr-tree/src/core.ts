// Pure logic for "a tree splitting on GR": one-split trees (stumps) on real FORCE 2020 rows, purity, the
// tree's own pick, and a small forest of stumps grown on bootstrap resamples. No ML library.
import { rng } from '../../shared/util.ts';

export type Lith = 'shale' | 'sand';

export interface Row {
	well: string;
	md_m: number;
	/** Gamma ray, API. */
	gr: number;
	lith: Lith;
}

export interface TreeData {
	schema: number;
	dataset: { title: string; source_url: string; licence: string; attribution: string; changes: string };
	train_wells: string[];
	new_well: string;
	train: Row[];
	new: Row[];
}

export interface Box {
	sand: number;
	shale: number;
}

export interface Split {
	/** GR below the cut-off. */
	left: Box;
	/** GR at or above the cut-off. */
	right: Box;
}

/** The slider's grid: every cut-off the learner (and the tree) can choose, in API. */
export const GRID = { min: 0, max: 150, step: 0.5 };

export function gridValues(g = GRID): number[] {
	const n = Math.round((g.max - g.min) / g.step);
	return Array.from({ length: n + 1 }, (_, i) => +(g.min + i * g.step).toFixed(4));
}

export function split(rows: Row[], cut: number): Split {
	const s: Split = { left: { sand: 0, shale: 0 }, right: { sand: 0, shale: 0 } };
	for (const r of rows) s[r.gr < cut ? 'left' : 'right'][r.lith] += 1;
	return s;
}

export const size = (b: Box) => b.sand + b.shale;

/** Share of the most common rock in the box (null for an empty box). */
export function purity(b: Box): number | null {
	const n = size(b);
	return n ? Math.max(b.sand, b.shale) / n : null;
}

/** Gini impurity of a box: 0 when it holds one rock only. */
export function gini(b: Box): number {
	const n = size(b);
	if (!n) return 0;
	const p = b.sand / n;
	return 1 - p * p - (1 - p) * (1 - p);
}

/** Size-weighted Gini of both boxes: what a real tree minimizes. */
export function splitGini(s: Split): number {
	const n = size(s.left) + size(s.right);
	return n ? (size(s.left) * gini(s.left) + size(s.right) * gini(s.right)) / n : 0;
}

export interface Leaves {
	left: Lith;
	right: Lith;
}

/** What each box answers: its majority rock (ties: sand below, shale above). */
export function leaves(s: Split): Leaves {
	return {
		left: s.left.shale > s.left.sand ? 'shale' : 'sand',
		right: s.right.sand > s.right.shale ? 'sand' : 'shale',
	};
}

export function predict(gr: number, cut: number, l: Leaves): Lith {
	return gr < cut ? l.left : l.right;
}

/** Share of rows whose rock matches the prediction of the stump (cut, leaves). */
export function accuracy(rows: Row[], cut: number, l: Leaves): number {
	if (!rows.length) return 0;
	return rows.filter((r) => predict(r.gr, cut, l) === r.lith).length / rows.length;
}

/** The tree's own pick: the grid cut-off with the lowest weighted Gini (first one on ties). */
export function bestCut(rows: Row[], grid = GRID): number {
	const sorted = [...rows].sort((a, b) => a.gr - b.gr);
	const total: Box = { sand: 0, shale: 0 };
	for (const r of sorted) total[r.lith] += 1;
	const left: Box = { sand: 0, shale: 0 };
	let i = 0;
	let best = grid.min;
	let bestG = Infinity;
	for (const cut of gridValues(grid)) {
		while (i < sorted.length && sorted[i].gr < cut) left[sorted[i++].lith] += 1;
		const g = splitGini({ left: { ...left }, right: { sand: total.sand - left.sand, shale: total.shale - left.shale } });
		if (g < bestG - 1e-12) {
			bestG = g;
			best = cut;
		}
	}
	return best;
}

export interface Stump {
	cut: number;
	leaves: Leaves;
}

/** Grow `n` stumps, each on a bootstrap resample (same size, drawn with replacement, seeded). */
export function growForest(rows: Row[], n: number, seed = 7): Stump[] {
	const next = rng(seed);
	const out: Stump[] = [];
	for (let t = 0; t < n; t++) {
		const sample = rows.map(() => rows[Math.floor(next() * rows.length)]);
		const cut = bestCut(sample);
		out.push({ cut, leaves: leaves(split(sample, cut)) });
	}
	return out;
}

/** How many of the trees say shale at this GR reading. */
export function shaleVotes(trees: Stump[], gr: number): number {
	return trees.filter((t) => predict(gr, t.cut, t.leaves) === 'shale').length;
}

/** Majority vote of the trees (a tie counts as sand). */
export function forestPredict(trees: Stump[], gr: number): Lith {
	return shaleVotes(trees, gr) * 2 > trees.length ? 'shale' : 'sand';
}

export function forestAccuracy(trees: Stump[], rows: Row[]): number {
	if (!rows.length || !trees.length) return 0;
	return rows.filter((r) => forestPredict(trees, r.gr) === r.lith).length / rows.length;
}

export function validateTreeData(d: unknown): d is TreeData {
	const x = d as TreeData;
	const okRow = (r: Row) => typeof r?.gr === 'number' && r.gr >= 0 && (r.lith === 'shale' || r.lith === 'sand') && typeof r.well === 'string';
	return (
		!!x &&
		Array.isArray(x.train) &&
		x.train.length > 0 &&
		Array.isArray(x.new) &&
		x.train.every(okRow) &&
		x.new.every(okRow) &&
		Array.isArray(x.train_wells) &&
		!x.train_wells.includes(x.new_well) &&
		!!x.dataset?.attribution
	);
}
