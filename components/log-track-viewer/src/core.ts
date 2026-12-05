// Pure, DOM-free logic for the log track viewer: contract types, null handling, scales, paths.
// Kept dependency-free so it runs in the browser, in Node tests and in the Well Assistant.

export interface WellMeta {
	id: string;
	name: string;
	source_url?: string;
	licence?: string;
	attribution?: string;
}

export interface DepthIndex {
	/** KB, RT, GL, MSL, ... */
	reference: string;
	/** MD or TVD. */
	type: string;
	unit: string;
	values: number[];
}

export interface CurveData {
	mnemonic: string;
	unit: string;
	description?: string;
	values: Array<number | null>;
}

/** The logs.json contract (data/samples/web/<well-id>/logs.json). */
export interface LogsJson {
	well: WellMeta;
	depth: DepthIndex;
	null_value?: number;
	curves: CurveData[];
}

export type ScaleType = 'linear' | 'log';

export interface CurveStyle {
	mnemonic: string;
	scale: ScaleType;
	/** Value drawn at the left edge of the track. May be larger than `right` (reversed scale, e.g. NPHI). */
	left: number;
	/** Value drawn at the right edge of the track. */
	right: number;
	/** Colour slot 1..4 (mapped to CSS variables) or any CSS colour. */
	color?: string;
	dashed?: boolean;
}

export interface TrackSpec {
	curves: CurveStyle[];
}

/** True when a sample must never be drawn: null, missing, non-finite or equal to the file's null value. */
export function isNull(v: number | null | undefined, nullValue?: number): boolean {
	if (v === null || v === undefined) return true;
	if (typeof v !== 'number' || !Number.isFinite(v)) return true;
	if (nullValue !== undefined && v === nullValue) return true;
	return false;
}

/** Map a value to a 0..1 fraction of track width. Returns null when the value cannot be placed (null, or ≤ 0 on a log scale). */
export function makeScale(style: Pick<CurveStyle, 'scale' | 'left' | 'right'>, nullValue?: number) {
	const { scale, left, right } = style;
	if (scale === 'log') {
		if (!(left > 0) || !(right > 0)) throw new Error('log scale needs positive left/right');
		const l0 = Math.log10(left);
		const span = Math.log10(right) - l0;
		return (v: number | null | undefined): number | null => {
			if (isNull(v, nullValue) || (v as number) <= 0) return null;
			return (Math.log10(v as number) - l0) / span;
		};
	}
	const span = right - left;
	return (v: number | null | undefined): number | null => {
		if (isNull(v, nullValue)) return null;
		return ((v as number) - left) / span;
	};
}

/**
 * Split a curve into contiguous runs of drawable samples. A null (or unplaceable) sample ends the
 * current run, so gaps stay gaps: nothing is ever interpolated across them.
 * Returns arrays of sample indices.
 */
export function drawableRuns(
	depths: ReadonlyArray<number>,
	values: ReadonlyArray<number | null>,
	xOf: (v: number | null | undefined) => number | null,
): number[][] {
	const runs: number[][] = [];
	let run: number[] = [];
	const n = Math.min(depths.length, values.length);
	for (let i = 0; i < n; i++) {
		const d = depths[i];
		const x = xOf(values[i]);
		if (x === null || typeof d !== 'number' || !Number.isFinite(d)) {
			if (run.length) runs.push(run);
			run = [];
			continue;
		}
		run.push(i);
	}
	if (run.length) runs.push(run);
	return runs;
}

/** SVG path data for one curve: one subpath per drawable run. Isolated samples become a zero-length dot. */
export function curvePath(
	depths: ReadonlyArray<number>,
	values: ReadonlyArray<number | null>,
	xOf: (v: number | null | undefined) => number | null,
	yOf: (d: number) => number,
	width: number,
): string {
	const r = (n: number) => Math.round(n * 100) / 100;
	const parts: string[] = [];
	for (const run of drawableRuns(depths, values, xOf)) {
		let seg = '';
		run.forEach((i, k) => {
			const x = r((xOf(values[i]) as number) * width);
			const y = r(yOf(depths[i]));
			seg += `${k === 0 ? 'M' : 'L'}${x} ${y}`;
		});
		if (run.length === 1) seg += 'l0 0';
		parts.push(seg);
	}
	return parts.join('');
}

/** Index of the sample nearest to depth `d` (depths monotonic, increasing or decreasing). */
export function nearestIndex(depths: ReadonlyArray<number>, d: number): number {
	const n = depths.length;
	if (n === 0) return -1;
	const asc = depths[n - 1] >= depths[0];
	let lo = 0;
	let hi = n - 1;
	while (hi - lo > 1) {
		const mid = (lo + hi) >> 1;
		if (asc ? depths[mid] <= d : depths[mid] >= d) lo = mid;
		else hi = mid;
	}
	return Math.abs(depths[lo] - d) <= Math.abs(depths[hi] - d) ? lo : hi;
}

/** Round tick positions between a and b (inclusive range), roughly `count` of them. */
export function niceTicks(a: number, b: number, count = 8): number[] {
	const lo = Math.min(a, b);
	const hi = Math.max(a, b);
	if (!(hi > lo)) return [lo];
	const raw = (hi - lo) / count;
	const mag = 10 ** Math.floor(Math.log10(raw));
	const step = [1, 2, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? 10 * mag;
	const ticks: number[] = [];
	for (let t = Math.ceil(lo / step) * step; t <= hi + 1e-9; t += step) ticks.push(Math.round(t * 1e6) / 1e6);
	return ticks;
}

/** Decade ticks for a log track (0.2..2000 → 1, 10, 100, 1000). */
export function logTicks(a: number, b: number): number[] {
	const lo = Math.min(a, b);
	const hi = Math.max(a, b);
	const ticks: number[] = [];
	for (let e = Math.ceil(Math.log10(lo)); 10 ** e <= hi * (1 + 1e-9); e++) ticks.push(10 ** e);
	return ticks;
}

/** Conventional default presentation for common mnemonics; unknown curves get a linear track on their own data range. */
export function defaultTracks(data: LogsJson): TrackSpec[] {
	const has = (m: string) => data.curves.some((c) => c.mnemonic.toUpperCase() === m);
	const tracks: TrackSpec[] = [];
	const used = new Set<string>();
	const add = (curves: CurveStyle[]) => {
		const present = curves.filter((c) => has(c.mnemonic));
		present.forEach((c) => used.add(c.mnemonic));
		if (present.length) tracks.push({ curves: present });
	};
	add([{ mnemonic: 'GR', scale: 'linear', left: 0, right: 150, color: '1' }]);
	add([{ mnemonic: 'RT', scale: 'log', left: 0.2, right: 2000, color: '2' }]);
	add([
		{ mnemonic: 'RHOB', scale: 'linear', left: 1.95, right: 2.95, color: '3' },
		{ mnemonic: 'NPHI', scale: 'linear', left: 0.45, right: -0.15, color: '4', dashed: true },
	]);
	for (const c of data.curves) {
		if (used.has(c.mnemonic.toUpperCase())) continue;
		const vals = c.values.filter((v) => !isNull(v, data.null_value)) as number[];
		const lo = vals.length ? Math.min(...vals) : 0;
		const hi = vals.length ? Math.max(...vals) : 1;
		tracks.push({ curves: [{ mnemonic: c.mnemonic, scale: 'linear', left: lo, right: hi === lo ? lo + 1 : hi, color: '2' }] });
	}
	return tracks;
}

export function formatValue(v: number): string {
	const a = Math.abs(v);
	if (a >= 1000) return v.toFixed(0);
	if (a >= 100) return v.toFixed(1);
	if (a >= 1) return v.toFixed(2);
	return v.toFixed(3);
}
