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
	/** Curve family ('gr', 'res', 'neu', 'den', 'son', 'other' → CSS token --ltv-<family>) or any CSS colour. */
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

/** True when the finite depths (nulls ignored) are strictly increasing, the precondition for nearestIndex. */
export function depthsIncreasing(depths: ReadonlyArray<number | null | undefined>): boolean {
	let prev = -Infinity;
	for (const d of depths) {
		if (d === null || d === undefined || !Number.isFinite(d)) continue;
		if (!(d > prev)) return false;
		prev = d;
	}
	return true;
}

/** Index of the sample nearest to depth `d` (depths must be sorted; check with depthsIncreasing first). */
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

export type CurveFamily = 'gr' | 'res' | 'neu' | 'den' | 'son' | 'other';

const norm = (u: string | undefined) => (u ?? '').trim().toLowerCase().replace(/\s+/g, '');

/** ohm.m, ohmm, ohm-m, OHMM, ohm·m, ohm_m (case-insensitive). */
export function isResistivityUnit(unit: string | undefined): boolean {
	return /^(ohm|Ω)[-.·_]?m(et(er|re)s?)?$/i.test(norm(unit));
}

/** The unit as shown in headers and readouts: never blank. */
export function unitLabel(unit: string | undefined, noUnit: string): string {
	const u = (unit ?? '').trim();
	return u === '' ? noUnit : u;
}

/** Log family from unit first (it is what the data says), mnemonic second. */
export function curveFamily(curve: Pick<CurveData, 'mnemonic' | 'unit'>): CurveFamily {
	const u = norm(curve.unit);
	const m = curve.mnemonic.trim().toUpperCase();
	if (isResistivityUnit(u)) return 'res';
	if (u === 'gapi' || u === 'api' || /^(GR|SGR|CGR|HSGR|ECGR)/.test(m)) return 'gr';
	if (/^(us|µs|μs)\/(ft|f|m)$/.test(u) || /^(DT|AC)/.test(m)) return 'son';
	if (/^(g\/cm3|g\/cc|kg\/m3)$/.test(u) || /^(RHOB|RHOZ|ZDEN|DEN|RHO8)/.test(m)) return 'den';
	if (/^(NPHI|TNPH|NPOR|CNL|NEU|APLC|PHIN|NPHS|TNPHI)/.test(m)) return 'neu';
	if (!u && /^(RT|ILD|ILM|LLD|LLS|RD|RS|RES|AT\d|AF\d|TBIT|M2R|RXO|MSFL)/.test(m)) return 'res';
	return 'other';
}

function finiteValues(c: CurveData, nullValue?: number): number[] {
	return (c.values.filter((v) => !isNull(v, nullValue)) as number[]).sort((a, b) => a - b);
}
const pct = (sorted: number[], p: number) => sorted[Math.min(sorted.length - 1, Math.floor(p * sorted.length))];

/** Conventional presentation for one curve: scale type, track range and colour family. */
export function curveStyle(curve: CurveData, nullValue?: number): CurveStyle {
	const family = curveFamily(curve);
	const u = norm(curve.unit);
	const base = { mnemonic: curve.mnemonic, color: family };
	const vals = () => finiteValues(curve, nullValue);
	switch (family) {
		case 'res':
			return { ...base, scale: 'log', left: 0.2, right: 2000 };
		case 'gr': {
			const v = vals();
			const p99 = v.length ? pct(v, 0.99) : 0;
			return { ...base, scale: 'linear', left: 0, right: Math.max(150, Math.ceil(p99 / 50) * 50) };
		}
		case 'den':
			return u === 'kg/m3' ? { ...base, scale: 'linear', left: 1950, right: 2950 } : { ...base, scale: 'linear', left: 1.95, right: 2.95 };
		case 'neu': {
			const v = vals();
			const percent = u === '%' || u === 'pu' || (!u && v.length > 0 && pct(v, 0.5) > 1);
			return percent ? { ...base, scale: 'linear', left: 45, right: -15 } : { ...base, scale: 'linear', left: 0.45, right: -0.15 };
		}
		case 'son':
			return u.endsWith('/m') ? { ...base, scale: 'linear', left: 460, right: 130 } : { ...base, scale: 'linear', left: 140, right: 40 };
		default: {
			const v = vals();
			const lo = v.length ? v[0] : 0;
			const hi = v.length ? v[v.length - 1] : 1;
			return { ...base, scale: 'linear', left: lo, right: hi === lo ? lo + 1 : hi };
		}
	}
}

const ORDER: CurveFamily[] = ['gr', 'res', 'den', 'neu', 'son', 'other'];

/** One track per curve, in the usual field order (GR, resistivity, density, neutron, sonic, others). */
export function defaultTracks(data: LogsJson): TrackSpec[] {
	return data.curves
		.map((c, i) => ({ style: curveStyle(c, data.null_value), i }))
		.sort((a, b) => ORDER.indexOf(a.style.color as CurveFamily) - ORDER.indexOf(b.style.color as CurveFamily) || a.i - b.i)
		.map(({ style }) => ({ curves: [style] }));
}

export function formatValue(v: number): string {
	const a = Math.abs(v);
	if (a >= 1000) return v.toFixed(0);
	if (a >= 100) return v.toFixed(1);
	if (a >= 1) return v.toFixed(2);
	return v.toFixed(3);
}
