// Pure, DOM-free logic for the waterfall / image viewer: contract types, validation, gaps,
// colour maps, rasterising and profile slices. Dependency-free: runs in the browser and in Node tests.

export type ColormapName = 'thermal' | 'diverging' | 'gray';
export type Direction = 'down' | 'up';

export interface Axis {
	label: string;
	unit: string;
	values: number[];
}

export interface YAxis extends Axis {
	/** "down": values grow downward (depth, well data). "up": values grow upward (frequency, elevation). */
	direction: Direction;
}

export interface Provenance {
	synthetic: boolean;
	note: string;
	licence: string;
}

/** One class of a categorical image: the value stored in z, its display name and a fixed colour (#rrggbb). */
export interface Category {
	value: number;
	name: string;
	color: string;
}

/** "mismatch": cells where z and the reference differ (categorical). "difference": z minus the reference (numeric). */
export type CompareMode = 'mismatch' | 'difference';

/** A second matrix on the same grid as z. When present, the image shows z compared with it. */
export interface CompareSpec {
	mode: CompareMode;
	/** What the reference is, e.g. "Interpreted facies". */
	label: string;
	values: Array<Array<number | null>>;
}

/** The waterfall.json contract. `z.values[i][j]` is the value at y[i], x[j] (row-major, one row per y). */
export interface WaterfallJson {
	title: string;
	x: Axis;
	y: YAxis;
	z: { label: string; unit: string; values: Array<Array<number | null>> };
	colormap: ColormapName;
	provenance: Provenance;
	/** Optional: z holds class values; the image uses these colours and a legend of names instead of the colour bar. */
	categories?: Category[];
	/** Optional: show z against a second matrix (mismatch or difference panel). */
	compare?: CompareSpec;
	/** Optional: profiles drawn on load at this slice, in axis values (nearest cell). */
	initial?: { x?: number; y?: number };
	/** Optional: colour limits [lo, hi] (clip outliers); values beyond show at the end colours. Readout and profiles stay true. */
	range?: [number, number];
}

export type RGB = [number, number, number];

/** A gap is anything that must never be coloured or drawn: null, missing, NaN, ±Infinity. */
export function isGap(v: unknown): boolean {
	return typeof v !== 'number' || !Number.isFinite(v);
}

function monotonic(values: ReadonlyArray<number>): boolean {
	if (values.length < 2) return true;
	const sign = Math.sign(values[1] - values[0]);
	if (sign === 0) return false;
	for (let i = 1; i < values.length; i++) {
		if (Math.sign(values[i] - values[i - 1]) !== sign) return false;
	}
	return true;
}

/** Problems that stop the viewer from drawing honestly. Empty list = OK. Codes, not prose (the UI translates). */
export function validateWaterfall(data: WaterfallJson): string[] {
	const errors: string[] = [];
	const xs = data?.x?.values;
	const ys = data?.y?.values;
	const rows = data?.z?.values;
	if (!Array.isArray(xs) || xs.length === 0) errors.push('x-empty');
	else if (xs.some(isGap) || !monotonic(xs)) errors.push('x-not-monotonic');
	if (!Array.isArray(ys) || ys.length === 0) errors.push('y-empty');
	else if (ys.some(isGap) || !monotonic(ys)) errors.push('y-not-monotonic');
	if (data?.y?.direction !== 'down' && data?.y?.direction !== 'up') errors.push('y-direction');
	if (!Array.isArray(rows)) errors.push('z-empty');
	else if (Array.isArray(ys) && rows.length !== ys.length) errors.push('z-rows');
	else if (Array.isArray(xs) && rows.some((r) => !Array.isArray(r) || r.length !== xs.length)) errors.push('z-cols');
	else if (zRange(rows, 'thermal') === null) errors.push('z-all-gaps');
	const shapeOk = !errors.some((e) => e.startsWith('z-') || e.startsWith('x-') || e.startsWith('y-'));
	if (data?.categories !== undefined) {
		if (!validCategories(data.categories)) errors.push('categories');
		else if (shapeOk) {
			const known = new Set(data.categories.map((c) => c.value));
			const outside = (m: ReadonlyArray<ReadonlyArray<number | null>>) => m.some((r) => r.some((v) => !isGap(v) && !known.has(v as number)));
			if (outside(rows)) errors.push('z-not-category');
			if (data.compare?.mode === 'mismatch' && Array.isArray(data.compare.values) && sameShape(data.compare.values, rows) && outside(data.compare.values)) {
				errors.push('compare-not-category');
			}
		}
	}
	if (data?.compare !== undefined) {
		const c = data.compare;
		if (c?.mode !== 'mismatch' && c?.mode !== 'difference') errors.push('compare-mode');
		if (shapeOk && (!Array.isArray(c?.values) || !sameShape(c.values, rows))) errors.push('compare-shape');
	}
	if (data?.range !== undefined) {
		const r = data.range;
		if (!Array.isArray(r) || r.length !== 2 || isGap(r[0]) || isGap(r[1]) || !(r[1] > r[0])) errors.push('range');
	}
	if (data?.initial !== undefined) {
		const i = data.initial;
		const bad = (v: unknown) => v !== undefined && isGap(v);
		if (typeof i !== 'object' || i === null || bad(i.x) || bad(i.y)) errors.push('initial');
	}
	return errors;
}

function sameShape(a: ReadonlyArray<ReadonlyArray<unknown>>, b: ReadonlyArray<ReadonlyArray<unknown>>): boolean {
	return a.length === b.length && a.every((r, i) => Array.isArray(r) && r.length === b[i].length);
}

const HEX = /^#[0-9a-f]{6}$/i;

/** Non-empty list, finite unique values, a name and a #rrggbb colour for each. */
export function validCategories(cats: unknown): cats is Category[] {
	if (!Array.isArray(cats) || cats.length === 0) return false;
	const seen = new Set<number>();
	for (const c of cats) {
		if (!c || isGap(c.value) || seen.has(c.value) || typeof c.name !== 'string' || typeof c.color !== 'string' || !HEX.test(c.color)) return false;
		seen.add(c.value);
	}
	return true;
}

/**
 * The matrix the image shows for a comparison of `a` (z) with `b` (the reference), cell by cell.
 * "mismatch": 0 where the two agree, 1 where they differ. "difference": a − b.
 * A gap in either matrix is a gap in the result: nothing is compared against a missing value.
 */
export function compareRows(
	a: ReadonlyArray<ReadonlyArray<number | null>>,
	b: ReadonlyArray<ReadonlyArray<number | null>>,
	mode: CompareMode,
): Array<Array<number | null>> {
	return a.map((row, i) =>
		row.map((v, j) => {
			const w = b[i]?.[j];
			if (isGap(v) || isGap(w)) return null;
			return mode === 'mismatch' ? ((v as number) === (w as number) ? 0 : 1) : (v as number) - (w as number);
		}),
	);
}

/** Cells where both matrices hold a real value, and how many of those agree exactly. */
export function agreement(a: ReadonlyArray<ReadonlyArray<number | null>>, b: ReadonlyArray<ReadonlyArray<number | null>>): { agree: number; total: number } {
	let agree = 0;
	let total = 0;
	a.forEach((row, i) =>
		row.forEach((v, j) => {
			const w = b[i]?.[j];
			if (isGap(v) || isGap(w)) return;
			total++;
			if (v === w) agree++;
		}),
	);
	return { agree, total };
}

/** Colour range: finite min/max (gaps ignored). Diverging maps are centred on 0: [-m, m] with m = max |z|. */
export function zRange(rows: ReadonlyArray<ReadonlyArray<number | null>>, colormap: ColormapName): [number, number] | null {
	let lo = Infinity;
	let hi = -Infinity;
	for (const row of rows) {
		for (const v of row) {
			if (isGap(v)) continue;
			if ((v as number) < lo) lo = v as number;
			if ((v as number) > hi) hi = v as number;
		}
	}
	if (lo > hi) return null;
	if (colormap === 'diverging') {
		const m = Math.max(Math.abs(lo), Math.abs(hi)) || 1;
		return [-m, m];
	}
	return hi > lo ? [lo, hi] : [lo - 0.5, hi + 0.5];
}

const hex = (h: string): RGB => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];

/** Control points, evenly spaced from low to high. Thermal = inferno; diverging = ColorBrewer RdBu (blue low, red high). */
const STOPS: Record<ColormapName, RGB[]> = {
	thermal: ['#000004', '#160b39', '#420a68', '#6a176e', '#932667', '#bc3754', '#dd513a', '#f37819', '#fca50a', '#f6d746', '#fcffa4'].map(hex),
	diverging: ['#2166ac', '#4393c3', '#92c5de', '#d1e5f0', '#f7f7f7', '#fddbc7', '#f4a582', '#d6604d', '#b2182b'].map(hex),
	gray: ['#000000', '#ffffff'].map(hex),
};

export function isColormap(name: unknown): name is ColormapName {
	return typeof name === 'string' && Object.hasOwn(STOPS, name);
}

/** Colour at fraction f (clamped to 0..1). */
export function colorAt(name: ColormapName, f: number): RGB {
	const stops = STOPS[isColormap(name) ? name : 'thermal'];
	const t = Math.min(1, Math.max(0, Number.isFinite(f) ? f : 0)) * (stops.length - 1);
	const i = Math.min(stops.length - 2, Math.floor(t));
	const k = t - i;
	const a = stops[i];
	const b = stops[i + 1];
	return [0, 1, 2].map((c) => Math.round(a[c] + (b[c] - a[c]) * k)) as RGB;
}

/**
 * For each of `pixels` pixels along one axis, the inclusive range [first, last] of cell indices it
 * overlaps, or null where no cell reaches. `edges` are the n + 1 cell edges as 0..1 fractions of the
 * axis, in data order (they may run backwards, e.g. y growing upward).
 */
export function pixelCells(edges: ReadonlyArray<number>, pixels: number): Array<[number, number] | null> {
	const out: Array<[number, number] | null> = Array.from({ length: pixels }, () => null);
	for (let k = 0; k < edges.length - 1; k++) {
		const lo = Math.min(edges[k], edges[k + 1]) * pixels;
		const hi = Math.max(edges[k], edges[k + 1]) * pixels;
		const p0 = Math.max(0, Math.floor(lo));
		const p1 = Math.min(pixels - 1, Math.max(p0, Math.ceil(hi) - 1));
		for (let p = p0; p <= p1; p++) {
			const r = out[p];
			out[p] = r ? [Math.min(r[0], k), Math.max(r[1], k)] : [k, k];
		}
	}
	return out;
}

/**
 * RGBA pixels (row-major, `xCells.length` wide) for the image. Each pixel shows the mean of the cells
 * it covers. If any of those cells is a gap the pixel is a gap: fully transparent (alpha 0), so the
 * hatched "no data" background shows through. Gaps are never coloured, interpolated or hidden by
 * downsampling.
 */
export function renderPixels(
	rows: ReadonlyArray<ReadonlyArray<number | null>>,
	xCells: ReadonlyArray<[number, number] | null>,
	yCells: ReadonlyArray<[number, number] | null>,
	colormap: ColormapName,
	range: [number, number],
): Uint8ClampedArray {
	const W = xCells.length;
	const H = yCells.length;
	const out = new Uint8ClampedArray(W * H * 4);
	const lut: RGB[] = Array.from({ length: 256 }, (_, k) => colorAt(colormap, k / 255));
	const [lo, hi] = range;
	const span = hi - lo || 1;
	for (let py = 0; py < H; py++) {
		const yc = yCells[py];
		if (!yc) continue;
		for (let px = 0; px < W; px++) {
			const xc = xCells[px];
			if (!xc) continue;
			let sum = 0;
			let n = 0;
			let gap = false;
			for (let i = yc[0]; i <= yc[1] && !gap; i++) {
				const row = rows[i];
				for (let j = xc[0]; j <= xc[1]; j++) {
					const v = row?.[j];
					if (isGap(v)) {
						gap = true;
						break;
					}
					sum += v as number;
					n++;
				}
			}
			if (gap || n === 0) continue; // stays [0, 0, 0, 0]
			const c = lut[Math.round(Math.min(1, Math.max(0, (sum / n - lo) / span)) * 255)];
			const p = (py * W + px) * 4;
			out[p] = c[0];
			out[p + 1] = c[1];
			out[p + 2] = c[2];
			out[p + 3] = 255;
		}
	}
	return out;
}

/**
 * Categorical image: each pixel shows the most common class among the cells it covers (ties go to the
 * higher class value, so in a mismatch image (0 agree, 1 differ) a half-and-half pixel shows "differ").
 * Classes are never averaged. As in renderPixels, a pixel touching any gap is a gap (alpha 0), and so
 * is a value with no colour.
 */
export function renderCategories(
	rows: ReadonlyArray<ReadonlyArray<number | null>>,
	xCells: ReadonlyArray<[number, number] | null>,
	yCells: ReadonlyArray<[number, number] | null>,
	colors: ReadonlyMap<number, RGB>,
): Uint8ClampedArray {
	const W = xCells.length;
	const H = yCells.length;
	const out = new Uint8ClampedArray(W * H * 4);
	const counts = new Map<number, number>();
	for (let py = 0; py < H; py++) {
		const yc = yCells[py];
		if (!yc) continue;
		for (let px = 0; px < W; px++) {
			const xc = xCells[px];
			if (!xc) continue;
			counts.clear();
			let gap = false;
			for (let i = yc[0]; i <= yc[1] && !gap; i++) {
				const row = rows[i];
				for (let j = xc[0]; j <= xc[1]; j++) {
					const v = row?.[j];
					if (isGap(v)) {
						gap = true;
						break;
					}
					counts.set(v as number, (counts.get(v as number) ?? 0) + 1);
				}
			}
			if (gap || counts.size === 0) continue;
			let best = 0;
			let bestN = -1;
			for (const [v, n] of counts) {
				if (n > bestN || (n === bestN && v > best)) {
					best = v;
					bestN = n;
				}
			}
			const c = colors.get(best);
			if (!c) continue;
			const p = (py * W + px) * 4;
			out[p] = c[0];
			out[p + 1] = c[1];
			out[p + 2] = c[2];
			out[p + 3] = 255;
		}
	}
	return out;
}

/** "#rrggbb" or "rgb(r, g, b)" / "rgba(...)" (as getComputedStyle returns) → RGB; null if unreadable. */
export function parseColor(css: string): RGB | null {
	const s = (css ?? '').trim();
	if (HEX.test(s)) return hex(s);
	const m = s.match(/^rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)/i);
	return m ? ([Number(m[1]), Number(m[2]), Number(m[3])].map((v) => Math.round(Math.min(255, Math.max(0, v)))) as RGB) : null;
}

/** Values along x at row i (horizontal profile). Gaps stay null. */
export function rowSlice(rows: ReadonlyArray<ReadonlyArray<number | null>>, i: number): Array<number | null> {
	return (rows[i] ?? []).map((v) => (isGap(v) ? null : (v as number)));
}

/** Values along y at column j (vertical profile). Gaps stay null. */
export function colSlice(rows: ReadonlyArray<ReadonlyArray<number | null>>, j: number): Array<number | null> {
	return rows.map((r) => (isGap(r?.[j]) ? null : (r[j] as number)));
}

/** Contiguous runs of non-gap indices. A profile line is drawn per run, so it never bridges a gap. */
export function runs(values: ReadonlyArray<number | null>): number[][] {
	const out: number[][] = [];
	let run: number[] = [];
	values.forEach((v, i) => {
		if (isGap(v)) {
			if (run.length) out.push(run);
			run = [];
		} else run.push(i);
	});
	if (run.length) out.push(run);
	return out;
}

/** Cell edges in value space (n + 1 of them): midpoints between centres, half a step outside the ends. */
export function cellEdges(values: ReadonlyArray<number>): number[] {
	const n = values.length;
	if (n === 1) return [values[0] - 0.5, values[0] + 0.5];
	const edges = [values[0] - (values[1] - values[0]) / 2];
	for (let i = 1; i < n; i++) edges.push((values[i - 1] + values[i]) / 2);
	edges.push(values[n - 1] + (values[n - 1] - values[n - 2]) / 2);
	return edges;
}

/** Index of the centre nearest to v (values monotonic, either direction). */
export function nearestIndex(values: ReadonlyArray<number>, v: number): number {
	const n = values.length;
	if (n === 0) return -1;
	const asc = values[n - 1] >= values[0];
	let lo = 0;
	let hi = n - 1;
	while (hi - lo > 1) {
		const mid = (lo + hi) >> 1;
		if (asc ? values[mid] <= v : values[mid] >= v) lo = mid;
		else hi = mid;
	}
	return Math.abs(values[lo] - v) <= Math.abs(values[hi] - v) ? lo : hi;
}

/** Round tick values between a and b, roughly `count` of them. */
export function niceTicks(a: number, b: number, count = 6): number[] {
	const lo = Math.min(a, b);
	const hi = Math.max(a, b);
	if (!(hi > lo)) return [lo];
	const raw = (hi - lo) / Math.max(1, count);
	const mag = 10 ** Math.floor(Math.log10(raw));
	const step = [1, 2, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? 10 * mag;
	const ticks: number[] = [];
	for (let t = Math.ceil(lo / step) * step; t <= hi + 1e-9; t += step) ticks.push(Math.round(t * 1e6) / 1e6);
	return ticks;
}

export function formatValue(v: number): string {
	const a = Math.abs(v);
	if (a >= 1000) return v.toFixed(0);
	if (a >= 100) return v.toFixed(1);
	if (a >= 1) return v.toFixed(2);
	if (a === 0) return '0';
	return v.toPrecision(3);
}

export interface AxisMap {
	/** Value range covered by the image (outer cell edges). */
	lo: number;
	hi: number;
	/** Value → 0..1 fraction of the image, from the left (x) or from the top (y). */
	frac(v: number): number;
	/** 0..1 fraction → value. */
	value(f: number): number;
	/** Cell edges as fractions, in data order (n + 1 of them). */
	edges: number[];
}

/**
 * Screen mapping for one axis. `flip` puts the high values at the start (left or top): use it for a
 * y axis with direction "up". With direction "down" (well data) depth grows downward.
 */
export function axisMap(values: ReadonlyArray<number>, flip: boolean): AxisMap {
	const e = cellEdges(values);
	const lo = Math.min(e[0], e[e.length - 1]);
	const hi = Math.max(e[0], e[e.length - 1]);
	const span = hi - lo || 1;
	const frac = (v: number) => (flip ? (hi - v) / span : (v - lo) / span);
	const value = (f: number) => (flip ? hi - f * span : lo + f * span);
	return { lo, hi, frac, value, edges: e.map(frac) };
}

/** Fill {name} placeholders in a UI string. */
export function fill(template: string, vars: Record<string, string | number>): string {
	return template.replace(/\{(\w+)\}/g, (m, k: string) => (k in vars ? String(vars[k]) : m));
}

/** "Label (unit)", or just the label when there is no unit. */
export function axisTitle(axis: { label: string; unit: string }, noUnit?: string): string {
	const u = (axis.unit ?? '').trim();
	if (u) return `${axis.label} (${u})`;
	return noUnit ? `${axis.label} (${noUnit})` : axis.label;
}
