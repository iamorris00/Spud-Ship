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
	/** Optional presentation: categorical tracks, bands, intervals, track groups (README, "Display options"). */
	display?: DisplaySpec;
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

// ---------------------------------------------------------------------------------------------
// Display options (all optional, additive): categorical tracks, P10-P90 bands, shaded depth
// intervals, reference lines, track groups that can be switched on and off. Contract in README.
// ---------------------------------------------------------------------------------------------

/** A visible string in the data: plain text, or one string per language ({"en": ..., "es": ...}). */
export type Text = string | Record<string, string>;

/** The string for `lang`; falls back to English, then to the first language given. */
export function resolveText(text: Text | undefined | null, lang = 'en'): string {
	if (text === undefined || text === null) return '';
	if (typeof text === 'string') return text;
	return text[lang] ?? text.en ?? Object.values(text)[0] ?? '';
}

export interface ClassSpec {
	value: number;
	name: Text;
	/** Any CSS colour. */
	color: string;
}

export interface ResolvedClass {
	value: number;
	name: string;
	color: string;
}

export type CurveRef = string | (Partial<CurveStyle> & { mnemonic: string });

export type TrackKind = 'curves' | 'categorical' | 'mismatch' | 'band' | 'intervals';

/** One track as written in `display.tracks`. `type` defaults to "curves". */
export interface DisplayTrack {
	type?: TrackKind;
	/** curves: mnemonics or style objects; mismatch: the two class columns compared [truth, prediction]. */
	curves?: CurveRef[];
	/** categorical: the class column. */
	curve?: string;
	/** categorical: key into display.classes. */
	classes?: string;
	/** band: the curves. All share one scale (default: the measured curve's usual scale). */
	low?: string;
	high?: string;
	mid?: string;
	measured?: string;
	scale?: ScaleType;
	left?: number;
	right?: number;
	title?: Text;
	/** Vertical reference lines (e.g. a tool ceiling) on a curves or band track. */
	refLines?: Array<{ value: number; label?: Text }>;
	/** Relative width (default 1). */
	width?: number;
	/** Group id: the track is shown only while its group is switched on. */
	group?: string;
}

export type IntervalSeverity = 'error' | 'warning' | 'info' | 'context';

export interface IntervalSpec {
	top: number;
	base: number;
	label?: Text;
	/** Longer text for the readout (hover / keyboard). */
	detail?: Text;
	severity?: IntervalSeverity;
	/** Shade only the tracks that show one of these curves (default: every track). */
	curves?: string[];
	/** Shade these parts instead of the whole top-base envelope; `curve` narrows a span to one curve. */
	spans?: Array<{ top: number; base: number; curve?: string }>;
}

export interface GroupSpec {
	id: string;
	label: Text;
	/** Shown when the viewer opens (default false). */
	visible?: boolean;
}

export interface DisplaySpec {
	tracks?: DisplayTrack[];
	classes?: Record<string, ClassSpec[]>;
	groups?: GroupSpec[];
	intervals?: IntervalSpec[];
}

/** A track as the viewer draws it. A plain `{curves}` track (the original TrackSpec) is a 'curves' track. */
export interface ResolvedTrack extends TrackSpec {
	kind?: TrackKind;
	title?: string;
	/** categorical: [class column]; mismatch: [truth, prediction]. */
	source?: string[];
	classes?: ResolvedClass[];
	band?: { low: string; high: string; mid?: string; measured?: string; style: CurveStyle };
	refLines?: Array<{ value: number; label: string }>;
	width?: number;
	group?: string;
}

export interface ResolvedInterval {
	top: number;
	base: number;
	label: string;
	detail: string;
	severity: IntervalSeverity;
	curves?: string[];
	spans: Array<{ top: number; base: number; curve?: string }>;
}

export interface ResolvedDisplay {
	tracks: ResolvedTrack[];
	groups: Array<{ id: string; label: string; visible: boolean; count: number }>;
	intervals: ResolvedInterval[];
}

const SEVERITY_LIST: IntervalSeverity[] = ['error', 'warning', 'info', 'context'];

/** Turn a `display` block into tracks the viewer can draw. A track naming a curve the file lacks is dropped. */
export function resolveDisplay(data: LogsJson, display: DisplaySpec, lang = 'en'): ResolvedDisplay {
	const byName = new Map(data.curves.map((c) => [c.mnemonic.toUpperCase(), c]));
	const has = (m: string | undefined): m is string => !!m && byName.has(m.toUpperCase());
	const classSets = new Map<string, ResolvedClass[]>();
	for (const [key, list] of Object.entries(display.classes ?? {})) {
		classSets.set(key, list.map((c) => ({ value: c.value, name: resolveText(c.name, lang), color: c.color })));
	}
	const styleOf = (ref: CurveRef): CurveStyle | null => {
		const m = typeof ref === 'string' ? ref : ref.mnemonic;
		const curve = byName.get(m.toUpperCase());
		if (!curve) return null;
		const auto = curveStyle(curve, data.null_value);
		return typeof ref === 'string' ? auto : { ...auto, ...ref };
	};
	const specs: DisplayTrack[] = display.tracks ?? defaultTracks(data).map((d) => ({ curves: d.curves.map((c) => c.mnemonic) }));
	const tracks: ResolvedTrack[] = [];
	for (const t of specs) {
		const kind = t.type ?? 'curves';
		const common = {
			kind,
			title: t.title === undefined ? undefined : resolveText(t.title, lang),
			width: t.width && t.width > 0 ? t.width : 1,
			group: t.group,
			refLines: (t.refLines ?? []).filter((r) => Number.isFinite(r.value)).map((r) => ({ value: r.value, label: resolveText(r.label, lang) })),
		};
		if (kind === 'curves') {
			const curves = (t.curves ?? []).map(styleOf).filter((s): s is CurveStyle => s !== null);
			if (curves.length) tracks.push({ ...common, curves });
		} else if (kind === 'categorical') {
			if (!has(t.curve)) continue;
			tracks.push({ ...common, curves: [], source: [t.curve], classes: classSets.get(t.classes ?? '') ?? [] });
		} else if (kind === 'mismatch') {
			const pair = (t.curves ?? []).map((c) => (typeof c === 'string' ? c : c.mnemonic));
			if (pair.length !== 2 || !pair.every((p) => has(p))) continue;
			tracks.push({ ...common, curves: [], source: pair });
		} else if (kind === 'band') {
			if (!has(t.low) || !has(t.high)) continue;
			const ref = byName.get((has(t.measured) ? t.measured : t.low).toUpperCase()) as CurveData;
			const auto = curveStyle(ref, data.null_value);
			const style: CurveStyle = { ...auto, scale: t.scale ?? auto.scale, left: t.left ?? auto.left, right: t.right ?? auto.right };
			const curves: CurveStyle[] = [];
			if (has(t.mid)) curves.push({ ...style, mnemonic: t.mid, dashed: true, color: 'band' });
			if (has(t.measured)) curves.push({ ...style, mnemonic: t.measured, dashed: false });
			tracks.push({
				...common,
				curves,
				band: { low: t.low, high: t.high, mid: has(t.mid) ? t.mid : undefined, measured: has(t.measured) ? t.measured : undefined, style },
			});
		} else if (kind === 'intervals') {
			tracks.push({ ...common, curves: [] });
		}
	}
	const groups = (display.groups ?? []).map((g) => ({
		id: g.id,
		label: resolveText(g.label, lang),
		visible: !!g.visible,
		count: tracks.filter((t) => t.group === g.id).length,
	}));
	const intervals: ResolvedInterval[] = (display.intervals ?? [])
		.filter((i) => Number.isFinite(i.top) && Number.isFinite(i.base))
		.map((i) => ({
			top: Math.min(i.top, i.base),
			base: Math.max(i.top, i.base),
			label: resolveText(i.label, lang),
			detail: resolveText(i.detail, lang),
			severity: SEVERITY_LIST.includes(i.severity as IntervalSeverity) ? (i.severity as IntervalSeverity) : 'warning',
			curves: i.curves,
			spans: i.spans?.length ? i.spans : [{ top: i.top, base: i.base }],
		}))
		.sort((a, b) => a.top - b.top);
	return { tracks, groups, intervals };
}

/** Upper-case mnemonics a track draws (decides which intervals shade it). */
export function trackCurves(track: ResolvedTrack): string[] {
	const out = track.curves.map((c) => c.mnemonic);
	if (track.source) out.push(...track.source);
	if (track.band) out.push(track.band.low, track.band.high);
	return out.map((m) => m.toUpperCase());
}

/** The [top, base] spans of `interval` to shade on `track`. An intervals track gets the envelope. */
export function intervalSpansForTrack(interval: ResolvedInterval, track: ResolvedTrack): Array<[number, number]> {
	if (track.kind === 'intervals') return [[interval.top, interval.base]];
	const names = new Set(trackCurves(track));
	const wanted = interval.curves?.map((c) => c.toUpperCase());
	if (wanted && !wanted.some((c) => names.has(c))) return [];
	return interval.spans
		.filter((s) => (s.curve ? names.has(s.curve.toUpperCase()) : true))
		.map((s) => [Math.min(s.top, s.base), Math.max(s.top, s.base)] as [number, number]);
}

export interface ClassBlock {
	value: number;
	top: number;
	base: number;
	start: number;
	end: number;
}

/**
 * Contiguous runs of one class value, as depth blocks. Blocks meet half-way between samples, so
 * neighbours touch; a null is a gap (no block), never a class.
 */
export function categoricalBlocks(depths: ReadonlyArray<number>, values: ReadonlyArray<number | null>, nullValue?: number): ClassBlock[] {
	const out: ClassBlock[] = [];
	const n = Math.min(depths.length, values.length);
	const ok = (i: number) => Number.isFinite(depths[i]) && !isNull(values[i], nullValue);
	const edgeAbove = (i: number) => (i > 0 && Number.isFinite(depths[i - 1]) ? (depths[i - 1] + depths[i]) / 2 : depths[i]);
	const edgeBelow = (i: number) => (i < n - 1 && Number.isFinite(depths[i + 1]) ? (depths[i] + depths[i + 1]) / 2 : depths[i]);
	let start = -1;
	for (let i = 0; i <= n; i++) {
		const good = i < n && ok(i);
		if (start >= 0 && (!good || values[i] !== values[start])) {
			out.push({ value: values[start] as number, top: edgeAbove(start), base: edgeBelow(i - 1), start, end: i - 1 });
			start = -1;
		}
		if (good && start < 0) start = i;
	}
	return out;
}

/** 1 where truth and prediction differ, 0 where they agree, null where either is missing. */
export function mismatchValues(a: ReadonlyArray<number | null>, b: ReadonlyArray<number | null>, nullValue?: number): Array<0 | 1 | null> {
	const n = Math.min(a.length, b.length);
	const out: Array<0 | 1 | null> = [];
	for (let i = 0; i < n; i++) {
		if (isNull(a[i], nullValue) || isNull(b[i], nullValue)) out.push(null);
		else out.push(a[i] === b[i] ? 0 : 1);
	}
	return out;
}

/** -1 below the band, 1 above it, 0 inside (edges count as inside), null when any value is missing. */
export function bandPosition(
	v: number | null | undefined,
	lo: number | null | undefined,
	hi: number | null | undefined,
	nullValue?: number,
): -1 | 0 | 1 | null {
	if (isNull(v, nullValue) || isNull(lo, nullValue) || isNull(hi, nullValue)) return null;
	const a = Math.min(lo as number, hi as number);
	const b = Math.max(lo as number, hi as number);
	if ((v as number) < a) return -1;
	if ((v as number) > b) return 1;
	return 0;
}

/** Measured samples inside, below and above the band. Samples with a missing value are not counted. */
export function bandStats(
	measured: ReadonlyArray<number | null>,
	low: ReadonlyArray<number | null>,
	high: ReadonlyArray<number | null>,
	nullValue?: number,
) {
	let inside = 0;
	let below = 0;
	let above = 0;
	const n = Math.min(measured.length, low.length, high.length);
	for (let i = 0; i < n; i++) {
		const p = bandPosition(measured[i], low[i], high[i], nullValue);
		if (p === 0) inside++;
		else if (p === -1) below++;
		else if (p === 1) above++;
	}
	return { n: inside + below + above, inside, below, above, outside: below + above };
}

/**
 * Place labels of height `heights[i]` wanted at `wanted[i]` (sorted top-down) inside [0, H]
 * without overlap: push down, then pull back up from the bottom. Returns each label's top.
 */
export function layoutLabels(wanted: ReadonlyArray<number>, heights: ReadonlyArray<number>, H: number, gap = 2): number[] {
	const n = wanted.length;
	const y = wanted.map((w) => Math.max(0, w));
	for (let i = 1; i < n; i++) y[i] = Math.max(y[i], y[i - 1] + heights[i - 1] + gap);
	if (n) y[n - 1] = Math.min(y[n - 1], H - heights[n - 1]);
	for (let i = n - 2; i >= 0; i--) y[i] = Math.min(y[i], y[i + 1] - heights[i] - gap);
	if (n) y[0] = Math.max(0, y[0]);
	for (let i = 1; i < n; i++) y[i] = Math.max(y[i], y[i - 1] + heights[i - 1] + gap);
	return y;
}

/** Side-by-side lanes for interval brackets: overlapping intervals never share a lane. Input sorted by top. */
export function assignLanes(items: ReadonlyArray<{ top: number; base: number }>): number[] {
	const laneEnds: number[] = [];
	return items.map(({ top, base }) => {
		let lane = laneEnds.findIndex((end) => end < top);
		if (lane < 0) lane = laneEnds.push(base) - 1;
		else laneEnds[lane] = base;
		return lane;
	});
}

/** Fill "{n} of {total}" style templates. Unknown keys stay as written. */
export function fill(template: string, values: Record<string, string | number>): string {
	return template.replace(/\{(\w+)\}/g, (m, k: string) => (k in values ? String(values[k]) : m));
}

/** Share as a percentage with one decimal, e.g. 0.8281 → "82.8%". */
export function percent(part: number, whole: number): string {
	return whole > 0 ? `${((100 * part) / whole).toFixed(1)}%` : '–';
}

/** A copy of the file whose curve descriptions are replaced by `map[mnemonic]` where given; other curves keep theirs. */
export function withDescriptions(data: LogsJson, map: Record<string, string>): LogsJson {
	return { ...data, curves: data.curves.map((c) => (typeof map[c.mnemonic] === 'string' ? { ...c, description: map[c.mnemonic] } : c)) };
}
