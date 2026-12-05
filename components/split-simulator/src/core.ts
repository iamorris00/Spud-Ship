// Pure logic for the split simulator: results contract, toggle state, and which rows are train or test.

export type SplitMode = 'random' | 'byWell';
export type ScenarioKey = 'random' | 'by_well' | 'random_depth' | 'by_well_depth';

export interface Score {
	accuracy: number;
	macro_f1: number;
	baseline: number;
}

export interface Scenario {
	folds: Score[];
	mean: Score;
}

export interface WellResult {
	name: string;
	n_rows: number;
	shale_share: number;
	/** Lithology class index for each of N depth blocks, shallow to deep. */
	strip: number[];
	/** Score of the by-well model on this well when it was held out. */
	by_well: Score;
}

export interface SplitResults {
	schema: number;
	dataset: { title: string; attribution: string; licence: string; licence_url: string; source_url: string; changes: string };
	settings: Record<string, unknown>;
	classes: { id: number; name: string; share: number }[];
	wells: WellResult[];
	/** Wells held out in each by-well fold. */
	by_well_folds: string[][];
	scenarios: Record<ScenarioKey, Scenario>;
	/** Optional per-language caption overrides, e.g. {"en": {"baselineHint": "..."}}. Applied over the labels passed in. */
	label_overrides?: Record<string, Record<string, string>>;
}

export interface SimState {
	mode: SplitMode;
	depth: boolean;
}

export function initialState(): SimState {
	return { mode: 'random', depth: false };
}

export function toggleMode(s: SimState): SimState {
	return { ...s, mode: s.mode === 'random' ? 'byWell' : 'random' };
}

export function toggleDepth(s: SimState): SimState {
	return { ...s, depth: !s.depth };
}

export function scenarioKey(s: SimState): ScenarioKey {
	if (s.mode === 'random') return s.depth ? 'random_depth' : 'random';
	return s.depth ? 'by_well_depth' : 'by_well';
}

/** Small seeded generator (mulberry32) so the drawn random split is the same on every load. */
export function rng(seed: number): () => number {
	let a = seed >>> 0;
	return () => {
		a = (a + 0x6d2b79f5) >>> 0;
		let t = a;
		t = Math.imul(t ^ (t >>> 15), t | 1);
		t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
}

/** true = test row. Random: each row independently 20% test. By-well: whole wells of the chosen fold. */
export function assignRows(r: SplitResults, mode: SplitMode, fold: number, seed = 7, testFraction = 0.2): boolean[][] {
	if (mode === 'byWell') {
		const held = new Set(r.by_well_folds[fold % r.by_well_folds.length] ?? []);
		return r.wells.map((w) => w.strip.map(() => held.has(w.name)));
	}
	const next = rng(seed);
	return r.wells.map((w) => w.strip.map(() => next() < testFraction));
}

export function validateResults(r: unknown): r is SplitResults {
	const x = r as SplitResults;
	if (!x || typeof x !== 'object' || !Array.isArray(x.wells) || !x.wells.length || !x.scenarios || !Array.isArray(x.classes)) return false;
	const okScore = (s: Score) => [s?.accuracy, s?.macro_f1, s?.baseline].every((v) => typeof v === 'number' && v >= 0 && v <= 1);
	for (const k of ['random', 'by_well', 'random_depth', 'by_well_depth'] as const) {
		const sc = x.scenarios[k];
		if (!sc || !Array.isArray(sc.folds) || !sc.folds.length || !okScore(sc.mean) || !sc.folds.every(okScore)) return false;
	}
	const names = new Set(x.wells.map((w) => w.name));
	return (
		x.wells.every((w) => w.strip.length > 0 && w.strip.every((c) => c >= 0 && c < x.classes.length) && okScore(w.by_well)) &&
		x.by_well_folds.flat().every((n) => names.has(n)) &&
		!!x.dataset?.attribution
	);
}

/** Caption overrides a results file asks for in `lang` (only string values, only keys the simulator knows are used by the caller). */
export function overridesFor(r: SplitResults, lang: string): Record<string, string> {
	const o = r.label_overrides?.[lang.slice(0, 2).toLowerCase()];
	if (!o || typeof o !== 'object') return {};
	return Object.fromEntries(Object.entries(o).filter(([, v]) => typeof v === 'string'));
}
