// Pure, DOM-free logic for the tile gallery: contract types, validation, bar geometry and tab-key navigation.
// Runs in the browser and in Node tests.

export interface TileItem {
	/** A PNG data URI (data:image/png;base64,...) or a site path (/data/...). Nothing else is accepted. */
	img: string;
	/** Dominant facies of the tile (index into `classes`). */
	label: number;
	/** Share of the tile's cells in each facies, one number per class (sums to about 1). */
	mix: number[];
	inline?: number;
	/** Cosine similarity to the query (neighbours only). */
	sim?: number;
}

export interface TileQuery {
	id: string;
	/** The facies this query stands for (index into `classes`). */
	facies: number;
	/** Over all held-out tiles of this facies: the share of answers that show the same facies. */
	precision_at_5?: number | null;
	/** The same share for answers drawn at random. */
	chance?: number;
	query: TileItem;
	neighbours: TileItem[];
}

export interface TileSeries {
	id: string;
	/** One value per category (0..1); null = not defined (the facies is absent from truth and prediction). */
	values: (number | null)[];
	/** A reference series (drawn hatched), e.g. the trained model the others are compared with. */
	ref?: boolean;
}

export interface TileChart {
	/** A class index, or "all" for the overall score. */
	categories: (number | 'all')[];
	series: TileSeries[];
}

/** The input contract. Names and sentences arrive through the labels, so the data holds no text. */
export interface TileSpec {
	id: string;
	classes: { id: number; color: string }[];
	queries: TileQuery[];
	chart?: TileChart;
}

const IMG = /^(data:image\/png;base64,[A-Za-z0-9+/=]+|\/[A-Za-z0-9_\-./]+)$/;
const COLOR = /^#[0-9a-fA-F]{6}$/;

/** Throws a plain Error when the spec does not have the contract's shape (so a bad file never half-renders). */
export function validateSpec(spec: TileSpec): TileSpec {
	const fail = (m: string): never => {
		throw new Error(`tile-gallery: ${m}`);
	};
	if (!spec || typeof spec.id !== 'string') fail('id missing');
	const nc = spec.classes?.length ?? 0;
	if (!nc) fail('classes missing');
	for (const c of spec.classes) if (!COLOR.test(c.color)) fail(`class ${c.id}: colour must be #rrggbb`);
	if (!spec.queries?.length) fail('queries missing');
	const item = (t: TileItem, where: string) => {
		if (!t || !IMG.test(t.img)) fail(`${where}: img must be a PNG data URI or a site path`);
		if (!Number.isInteger(t.label) || t.label < 0 || t.label >= nc) fail(`${where}: label out of range`);
		if (!Array.isArray(t.mix) || t.mix.length !== nc || t.mix.some((v) => !(v >= 0 && v <= 1.0001))) fail(`${where}: mix must hold ${nc} shares in 0..1`);
	};
	for (const q of spec.queries) {
		if (!Number.isInteger(q.facies) || q.facies < 0 || q.facies >= nc) fail(`${q.id}: facies out of range`);
		item(q.query, `${q.id} query`);
		q.neighbours.forEach((n, i) => item(n, `${q.id} neighbour ${i}`));
	}
	if (spec.chart) {
		const n = spec.chart.categories.length;
		for (const s of spec.chart.series) if (s.values.length !== n) fail(`series ${s.id}: expected ${n} values`);
	}
	return spec;
}

/** Bar length in percent for a 0..1 score; null or NaN gives 0; values outside 0..1 are clamped. */
export function barPercent(v: number | null | undefined): number {
	if (v === null || v === undefined || Number.isNaN(v)) return 0;
	return Math.round(Math.min(1, Math.max(0, v)) * 1000) / 10;
}

export function fmt(v: number | null | undefined, digits = 2): string {
	return v === null || v === undefined || Number.isNaN(v) ? '–' : v.toFixed(digits);
}

/** Does this neighbour show the query's facies? (the tile's true dominant facies, not a prediction) */
export function sameFacies(q: TileQuery, n: TileItem): boolean {
	return n.label === q.query.label;
}

/** Tab to select for a key press (Left/Right wrap, Home/End), or null for any other key. */
export function nextTab(key: string, current: number, n: number): number | null {
	if (n <= 0) return null;
	if (key === 'ArrowRight' || key === 'ArrowDown') return (current + 1) % n;
	if (key === 'ArrowLeft' || key === 'ArrowUp') return (current - 1 + n) % n;
	if (key === 'Home') return 0;
	if (key === 'End') return n - 1;
	return null;
}
