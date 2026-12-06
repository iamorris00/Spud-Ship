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
	/** Optional short display name, used when `well_labels` is "name" (falls back to `name`). */
	label?: string;
	/** Optional predicted class per block for each scenario (out-of-fold; by well = this well held out). Same length as `strip`. */
	predicted?: Partial<Record<ScenarioKey, number[]>>;
	/** Optional error of each scenario on this well, in `error_figure.unit` (e.g. median stand error in %). */
	error?: Partial<Record<ScenarioKey, number>>;
}

export interface ErrorFigure {
	/** Unit printed after each value, e.g. "%". */
	unit?: string;
	/** Optional acceptance limit, drawn as a line. */
	threshold?: number;
	/** Decimals shown (default 0). */
	decimals?: number;
}

export interface SplitResults {
	schema: number;
	dataset: { title: string; attribution: string; licence: string; licence_url: string; source_url: string; changes: string };
	settings: Record<string, unknown>;
	/** `color` (optional, CSS colour) replaces the default palette entry for that class. */
	classes: { id: number; name: string; share: number; color?: string }[];
	wells: WellResult[];
	/** Wells held out in each by-well fold. */
	by_well_folds: string[][];
	scenarios: Record<ScenarioKey, Scenario>;
	/** Optional per-language caption overrides, e.g. {"en": {"baselineHint": "..."}}. Applied over the labels passed in. */
	label_overrides?: Record<string, Record<string, string>>;
	/** Optional: "name" labels each well column with its label or name instead of its number (default "index"). */
	well_labels?: 'index' | 'name';
	/** Optional: draws the per-well `error` values as a bar chart. */
	error_figure?: ErrorFigure;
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

/** The two predicted strips shown for a state: the random-split one and the by-well one (with depth if ticked). */
export function predictedKeys(s: SimState): { random: ScenarioKey; byWell: ScenarioKey } {
	return s.depth ? { random: 'random_depth', byWell: 'by_well_depth' } : { random: 'random', byWell: 'by_well' };
}

/** True when every well carries predicted strips for the random and by-well scenarios (switches on the true-vs-predicted layout). */
export function hasPredictions(r: SplitResults): boolean {
	return r.wells.every((w) => Array.isArray(w.predicted?.random) && Array.isArray(w.predicted?.by_well));
}

/** Predicted strip for a scenario, falling back to the scenario without depth when the depth one is missing. */
export function predictedStrip(w: WellResult, key: ScenarioKey): number[] | undefined {
	return w.predicted?.[key] ?? w.predicted?.[key === 'random_depth' ? 'random' : key === 'by_well_depth' ? 'by_well' : key];
}

/** Per-well error for a scenario, same fallback as `predictedStrip`. */
export function wellError(w: WellResult, key: ScenarioKey): number | undefined {
	return w.error?.[key] ?? w.error?.[key === 'random_depth' ? 'random' : key === 'by_well_depth' ? 'by_well' : key];
}

/** Blocks where the predicted class differs from the true class. */
export function mismatches(truth: number[], pred: number[]): boolean[] {
	return truth.map((c, i) => pred[i] !== c);
}

/** Text shown under a well column: its number (default) or its label/name when the file asks for names. */
export function wellLabel(r: SplitResults, wi: number): string {
	const w = r.wells[wi];
	return r.well_labels === 'name' ? (w.label ?? w.name) : String(wi + 1);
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
	const okStrip = (w: WellResult, p: unknown) => Array.isArray(p) && p.length === w.strip.length && p.every((c) => Number.isInteger(c) && c >= 0 && c < x.classes.length);
	const okOptional = (w: WellResult) =>
		(w.label === undefined || typeof w.label === 'string') &&
		(w.predicted === undefined || (typeof w.predicted === 'object' && Object.values(w.predicted).every((p) => okStrip(w, p)))) &&
		(w.error === undefined || (typeof w.error === 'object' && Object.values(w.error).every((v) => typeof v === 'number' && Number.isFinite(v) && v >= 0)));
	if (x.well_labels !== undefined && x.well_labels !== 'index' && x.well_labels !== 'name') return false;
	if (x.error_figure !== undefined && (typeof x.error_figure !== 'object' || (x.error_figure.threshold !== undefined && typeof x.error_figure.threshold !== 'number'))) return false;
	if (!x.wells.every(okOptional)) return false;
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
