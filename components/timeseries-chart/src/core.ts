// Pure, DOM-free logic for the time-series chart: contract types, gaps, on-bottom bands, scales, ticks.
// Dependency-free so it runs in the browser, in Node tests and in the Well Assistant.

export interface WellMeta {
	id: string;
	name: string;
	source_url?: string;
	licence?: string;
	attribution?: string;
}

export interface TimeIndex {
	label?: string;
	/** Unit of `values`: seconds, minutes, hours, or calendar months ('mo', for monthly production). */
	unit: 's' | 'min' | 'h' | 'mo';
	/** Strictly increasing. */
	values: number[];
	/** Clock time of values[0] (local, no zone), e.g. "2020-11-24T13:00:00". When present, ticks show clock time.
	 *  With unit 'mo' it is the calendar month of values[0], "YYYY-MM", and ticks show months. */
	start_local?: string;
	[extra: string]: unknown;
}

export interface Channel {
	id: string;
	label: string;
	/** null (or empty) when the source does not state the unit: the chart says so, it never guesses. */
	unit: string | null;
	description?: string;
	values: Array<number | null>;
	[extra: string]: unknown;
}

export interface TimeEvent {
	/** Time in the same unit as time.values. */
	t: number;
	/** Machine key; the visible text comes from the chart's `eventLabels[kind]`. */
	kind: string;
	/** Optional duration (same unit as time.values). */
	duration?: number;
	label?: string;
}

/** The drilling_window.json contract (components/timeseries-chart/README.md). */
export interface TimeSeriesJson {
	well: WellMeta;
	time: TimeIndex;
	channels: Channel[];
	/** 1 = on bottom, 0 = off bottom, null = unknown. Off-bottom runs become shaded bands. */
	on_bottom?: { values: Array<number | null>; rule?: string; threshold_ft?: number; [extra: string]: unknown };
	events?: TimeEvent[];
	[extra: string]: unknown;
}

/** P10/P50/P90 forecast for one channel (lab 5.1). Times in the same unit as time.values. */
export interface ForecastFan {
	channel: string;
	t: number[];
	p10: Array<number | null>;
	p50: Array<number | null>;
	p90: Array<number | null>;
}

export interface Band {
	t0: number;
	t1: number;
	/** Visible name of a labelled time window (legend and, when it fits, inside the band). Unlabelled = off bottom. */
	label?: string;
	/** Palette token ('c1'...'c8', 'ink', 'accent', 'muted') or CSS colour for a labelled window. */
	color?: string;
}

/** A band given by times, or by event kinds looked up in data.events (`to` falls back to `from` + its duration). */
export interface BandSpec {
	t0?: number;
	t1?: number;
	from?: string;
	to?: string;
	label?: string;
	color?: string;
}

/** Horizontal line across one lane. `value` is a number, or a dotted path into `data.stats` (e.g. "thresholds.ml"). */
export interface Threshold {
	value: number | string;
	label?: string;
	color?: string;
	/** Append the value and the lane unit to the label (default true). */
	showValue?: boolean;
}

export type Point = [number, number];

/** True when a sample must never be drawn or averaged: null, undefined, NaN or ±Infinity. */
export function isGap(v: number | null | undefined): boolean {
	return v === null || v === undefined || typeof v !== 'number' || !Number.isFinite(v);
}

/** Time must be strictly increasing (nulls are not allowed in the index). */
export function timeIncreasing(t: number[]): boolean {
	for (let i = 1; i < t.length; i++) if (!(t[i] > t[i - 1])) return false;
	return t.length > 0 && t.every((v) => Number.isFinite(v));
}

/**
 * Split a series into drawable runs of consecutive real samples. A null/NaN sample ends the run, so the
 * line is never bridged across it. Indices limited to [i0, i1].
 */
export function runs(values: ArrayLike<number | null>, i0 = 0, i1 = values.length - 1): Array<[number, number]> {
	const out: Array<[number, number]> = [];
	let start = -1;
	for (let i = Math.max(0, i0); i <= Math.min(values.length - 1, i1); i++) {
		if (isGap(values[i])) {
			if (start >= 0) out.push([start, i - 1]);
			start = -1;
		} else if (start < 0) start = i;
	}
	if (start >= 0) out.push([start, Math.min(values.length - 1, i1)]);
	return out;
}

/** Polyline subpaths in pixel space, one per run. The canvas draws each with moveTo + lineTo only. */
export function segments(
	t: number[],
	values: ArrayLike<number | null>,
	xOf: (t: number) => number,
	yOf: (v: number) => number,
	i0 = 0,
	i1 = t.length - 1,
): Point[][] {
	return runs(values, i0, i1).map(([a, b]) => {
		const pts: Point[] = [];
		for (let i = a; i <= b; i++) pts.push([xOf(t[i]), yOf(values[i] as number)]);
		return pts;
	});
}

/**
 * Fan polygons (P10 to P90), split wherever either bound is missing, so a band never spans a gap.
 * Each polygon runs along P90 forward and P10 back.
 */
export function fanPolygons(fan: ForecastFan, xOf: (t: number) => number, yOf: (v: number) => number): Point[][] {
	const both = fan.t.map((_, i) => (isGap(fan.p10[i]) || isGap(fan.p90[i]) ? null : 0));
	return runs(both).map(([a, b]) => {
		const poly: Point[] = [];
		for (let i = a; i <= b; i++) poly.push([xOf(fan.t[i]), yOf(fan.p90[i] as number)]);
		for (let i = b; i >= a; i--) poly.push([xOf(fan.t[i]), yOf(fan.p10[i] as number)]);
		return poly;
	});
}

/**
 * On-bottom mask: 1 when bit depth >= hole depth - threshold, 0 when above, null when either is missing.
 * Same rule and default threshold (0.5 ft) as site/scripts/build_drilling_sample.py. Units must match.
 */
export function onBottomMask(
	bitDepth: ArrayLike<number | null>,
	holeDepth: ArrayLike<number | null>,
	threshold = 0.5,
): Array<0 | 1 | null> {
	const out: Array<0 | 1 | null> = [];
	for (let i = 0; i < bitDepth.length; i++) {
		const b = bitDepth[i];
		const h = holeDepth[i];
		out.push(isGap(b) || isGap(h) ? null : (b as number) >= (h as number) - threshold ? 1 : 0);
	}
	return out;
}

/**
 * Off-bottom bands from a mask. A run of 0s at samples i..j shades [t[i], t[j+1]) (up to the next sample,
 * which is on bottom or unknown), or [t[i], t[j]] at the end of the record. Unknown (null) is never shaded.
 */
export function offBottomBands(t: number[], mask: ArrayLike<number | null>): Band[] {
	const bands: Band[] = [];
	let start = -1;
	for (let i = 0; i <= mask.length; i++) {
		const off = i < mask.length && mask[i] === 0;
		if (off && start < 0) start = i;
		if (!off && start >= 0) {
			bands.push({ t0: t[start], t1: i < t.length ? t[i] : t[i - 1] });
			start = -1;
		}
	}
	return bands;
}

/** Arithmetic mean of the real samples, optionally only where `where[i]` is 1. Null when nothing qualifies. */
export function mean(values: ArrayLike<number | null>, where?: ArrayLike<number | null>): number | null {
	let s = 0;
	let n = 0;
	for (let i = 0; i < values.length; i++) {
		if (isGap(values[i])) continue;
		if (where && where[i] !== 1) continue;
		s += values[i] as number;
		n++;
	}
	return n ? s / n : null;
}

/** Index of the sample nearest to time `x` (t strictly increasing). */
export function nearestIndex(t: number[], x: number): number {
	let lo = 0;
	let hi = t.length - 1;
	if (x <= t[lo]) return lo;
	if (x >= t[hi]) return hi;
	while (hi - lo > 1) {
		const mid = (lo + hi) >> 1;
		if (t[mid] <= x) lo = mid;
		else hi = mid;
	}
	return x - t[lo] <= t[hi] - x ? lo : hi;
}

/** First index with t >= x (or t.length). */
export function lowerBound(t: number[], x: number): number {
	let lo = 0;
	let hi = t.length;
	while (lo < hi) {
		const mid = (lo + hi) >> 1;
		if (t[mid] < x) lo = mid + 1;
		else hi = mid;
	}
	return lo;
}

function quantileSorted(sorted: number[], q: number): number {
	const pos = (sorted.length - 1) * q;
	const lo = Math.floor(pos);
	const hi = Math.ceil(pos);
	return sorted[lo] + (sorted[hi] - sorted[lo]) * (pos - lo);
}

/**
 * Lane value domain. Uses the full data range unless a few spikes dominate it (beyond 3x the P0.5-P99.5 span),
 * in which case the domain is the percentile range and `clipped` is true: spikes then run off the lane edge and
 * the readout marks them "off scale". Spikes are never removed.
 */
export function laneDomain(series: Array<ArrayLike<number | null>>, extra: number[] = []): { min: number; max: number; clipped: boolean } {
	const vals: number[] = [];
	for (const s of series) for (let i = 0; i < s.length; i++) if (!isGap(s[i])) vals.push(s[i] as number);
	if (!vals.length) return { min: 0, max: 1, clipped: false };
	vals.sort((a, b) => a - b);
	let min = vals[0];
	let max = vals[vals.length - 1];
	const lo = quantileSorted(vals, 0.005);
	const hi = quantileSorted(vals, 0.995);
	const span = hi - lo;
	let clipped = false;
	if (span > 0 && (max - hi > 3 * span || lo - min > 3 * span)) {
		min = lo;
		max = hi;
		clipped = true;
	}
	for (const e of extra) if (Number.isFinite(e)) (min = Math.min(min, e)), (max = Math.max(max, e));
	if (max === min) {
		const pad = Math.abs(max) * 0.05 || 1;
		return { min: min - pad, max: max + pad, clipped };
	}
	const pad = (max - min) * 0.06;
	// padding never invents a sign the data does not have (an all-positive channel does not get a negative axis)
	const lo2 = min >= 0 ? Math.max(0, min - pad) : min - pad;
	const hi2 = max <= 0 ? Math.min(0, max + pad) : max + pad;
	return { min: lo2, max: hi2, clipped };
}

/** About `count` round tick values between a and b. */
export function niceTicks(a: number, b: number, count = 5): number[] {
	const lo = Math.min(a, b);
	const hi = Math.max(a, b);
	if (!(hi > lo)) return [lo];
	const raw = (hi - lo) / Math.max(1, count);
	const mag = 10 ** Math.floor(Math.log10(raw));
	const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? 10 * mag;
	const out: number[] = [];
	for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-9; v += step) out.push(Number(v.toPrecision(12)));
	return out;
}

const SECONDS: Record<Exclude<TimeIndex['unit'], 'mo'>, number> = { s: 1, min: 60, h: 3600 };

/** Month index (year * 12 + month - 1) of a "YYYY-MM..." start, or null. */
function startMonth(startLocal?: string): number | null {
	const m = startLocal ? /^(\d{4})-(\d{2})/.exec(startLocal) : null;
	return m ? Number(m[1]) * 12 + Number(m[2]) - 1 : null;
}

/** Month ticks (unit 'mo'): steps of 1, 3, 6, 12, 24, 60 or 120 months, on calendar boundaries when the start is known. */
export function monthTicks(t0: number, t1: number, maxTicks: number, startLocal?: string): number[] {
	const step = [1, 3, 6, 12, 24, 60, 120].find((s) => (t1 - t0) / s <= maxTicks) ?? 120;
	const origin = startMonth(startLocal) ?? 0;
	const out: number[] = [];
	for (let m = Math.ceil((t0 + origin) / step) * step - origin; m <= t1 + 1e-9; m += step) out.push(m);
	return out;
}

/** "YYYY-MM" for unit 'mo' with a known start, otherwise "+n" months since the start. */
export function formatMonth(t: number, startLocal?: string): string {
	const n = Math.round(t);
	const m0 = startMonth(startLocal);
	if (m0 === null) return `${n < 0 ? '-' : '+'}${Math.abs(n)}`;
	const k = m0 + n;
	return `${Math.floor(k / 12)}-${String((((k % 12) + 12) % 12) + 1).padStart(2, '0')}`;
}

/** Round time ticks (in the data's unit) for a span, aligned to the clock when a start time is known. */
export function timeTicks(t0: number, t1: number, unit: TimeIndex['unit'], maxTicks: number, startLocal?: string): number[] {
	if (unit === 'mo') return monthTicks(t0, t1, maxTicks, startLocal);
	const k = SECONDS[unit];
	const span = (t1 - t0) * k;
	const steps = [10, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 10800, 21600, 43200, 86400];
	const step = steps.find((s) => span / s <= maxTicks) ?? 86400;
	// offset so that ticks fall on round clock times
	const origin = startLocal ? clockSeconds(startLocal) : 0;
	const first = Math.ceil((t0 * k + origin) / step) * step - origin;
	const out: number[] = [];
	for (let s = first; s <= t1 * k + 1e-9; s += step) out.push(s / k);
	return out;
}

/** Seconds since local midnight for "YYYY-MM-DDTHH:MM:SS". */
export function clockSeconds(startLocal: string): number {
	const m = /T?(\d{1,2}):(\d{2})(?::(\d{2}))?/.exec(startLocal.slice(10));
	if (!m) return 0;
	return Number(m[1]) * 3600 + Number(m[2]) * 60 + Number(m[3] ?? 0);
}

const pad2 = (n: number) => String(Math.floor(n)).padStart(2, '0');

/** "HH:MM" (or "HH:MM:SS" with seconds) clock text, or "+h:mm" elapsed text when no start time is known. */
export function formatTime(t: number, unit: TimeIndex['unit'], startLocal?: string, seconds = false): string {
	if (unit === 'mo') return formatMonth(t, startLocal);
	const s = Math.round(t * SECONDS[unit]);
	if (startLocal) {
		const c = (((clockSeconds(startLocal) + s) % 86400) + 86400) % 86400;
		return `${pad2(c / 3600)}:${pad2((c % 3600) / 60)}${seconds ? `:${pad2(c % 60)}` : ''}`;
	}
	const sign = s < 0 ? '-' : '+';
	const a = Math.abs(s);
	return `${sign}${Math.floor(a / 3600)}:${pad2((a % 3600) / 60)}${seconds ? `:${pad2(a % 60)}` : ''}`;
}

/** Elapsed text "h:mm:ss" from the window start. */
export function formatElapsed(t: number, unit: TimeIndex['unit']): string {
	if (unit === 'mo') return String(Math.round(t));
	const s = Math.round(t * SECONDS[unit]);
	return `${Math.floor(s / 3600)}:${pad2((s % 3600) / 60)}:${pad2(s % 60)}`;
}

const formatters = new Map<string, Intl.NumberFormat>();
function nf(locale: string, digits: number, fixed: boolean): Intl.NumberFormat {
	const key = `${locale}|${digits}|${fixed}`;
	let f = formatters.get(key);
	if (!f) {
		f = new Intl.NumberFormat(locale, { maximumFractionDigits: digits, minimumFractionDigits: fixed ? digits : 0 });
		formatters.set(key, f);
	}
	return f;
}

/** Readout number: 2 decimals below 10, 1 decimal below 10,000, none above. Locale-aware grouping. */
export function formatValue(v: number, locale = 'en'): string {
	const a = Math.abs(v);
	return nf(locale, a >= 10000 ? 0 : a >= 10 ? 1 : 2, true).format(v);
}

/** Fixed decimals with locale grouping. */
export function formatFixed(v: number, digits: number, locale = 'en'): string {
	return nf(locale, digits, true).format(v);
}

/** Decimals the data actually carries (0-3), from up to `sample` real values. The readout shows no more than that. */
export function dataDecimals(values: ArrayLike<number | null>, sample = 500): number {
	let d = 0;
	let n = 0;
	for (let i = 0; i < values.length && n < sample; i++) {
		const v = values[i];
		if (isGap(v)) continue;
		n++;
		const str = String(v);
		const dot = str.indexOf('.');
		if (dot >= 0 && !str.includes('e')) d = Math.max(d, str.length - dot - 1);
	}
	return Math.min(d, 3);
}

/** Axis tick number: no trailing zeros ("0", "40", "2,000", "0.25"). */
export function formatTick(v: number, locale = 'en'): string {
	return nf(locale, 3, false).format(v);
}

/** Visible unit: the unit, or the "unit not stated" label. Never blank, never guessed. */
export function unitLabel(unit: string | null | undefined, notStated: string): string {
	return unit && unit.trim() ? unit : notStated;
}

/**
 * Resolve band specs to times. `from`/`to` name event kinds: t0 is the first `from` event, t1 the first `to` event at
 * or after it (or `from` + its duration when `to` is absent). Specs that cannot be resolved, or that run backwards,
 * are dropped rather than guessed.
 */
export function resolveBands(specs: BandSpec[], events: TimeEvent[] = []): Band[] {
	const out: Band[] = [];
	for (const s of specs) {
		const start = s.from !== undefined ? events.find((e) => e.kind === s.from) : undefined;
		const t0 = s.t0 ?? start?.t;
		let t1 = s.t1;
		if (t1 === undefined && s.to !== undefined && t0 !== undefined) t1 = events.find((e) => e.kind === s.to && e.t >= t0)?.t;
		if (t1 === undefined && start?.duration !== undefined && s.to === undefined) t1 = start.t + start.duration;
		if (t0 === undefined || t1 === undefined || !Number.isFinite(t0) || !Number.isFinite(t1) || t1 < t0) continue;
		const b: Band = { t0, t1 };
		if (s.label !== undefined) b.label = s.label;
		if (s.color !== undefined) b.color = s.color;
		out.push(b);
	}
	return out;
}

/** A number at a dotted path inside `stats` (e.g. "thresholds.threshold"), or null when absent or not finite. */
export function statValue(stats: unknown, path: string): number | null {
	let v: unknown = stats;
	for (const k of path.split('.')) {
		if (v === null || typeof v !== 'object') return null;
		v = (v as Record<string, unknown>)[k];
	}
	return typeof v === 'number' && Number.isFinite(v) ? v : null;
}

/** Threshold value: the number itself, or the number at `value` as a path in data.stats. Null when it cannot be found. */
export function thresholdValue(th: Threshold, stats: unknown): number | null {
	if (typeof th.value === 'number') return Number.isFinite(th.value) ? th.value : null;
	return statValue(stats, th.value);
}

/**
 * Spans where a 0/1 flag channel is raised (any real value other than 0). A run at samples i..j covers
 * [t[i], t[j+1]) up to the next sample, or [t[i], t[j]] at the end. Gaps are neither raised nor bridged.
 */
export function flagRuns(t: number[], values: ArrayLike<number | null>): Band[] {
	const out: Band[] = [];
	let start = -1;
	for (let i = 0; i <= values.length; i++) {
		const on = i < values.length && !isGap(values[i]) && values[i] !== 0;
		if (on && start < 0) start = i;
		if (!on && start >= 0) {
			out.push({ t0: t[start], t1: i < t.length ? t[i] : t[i - 1] });
			start = -1;
		}
	}
	return out;
}

/** Median spacing of a strictly increasing time index (up to `sample` steps), or 0 with fewer than two samples. */
export function medianStep(t: number[], sample = 2000): number {
	const d: number[] = [];
	for (let i = 1; i < t.length && d.length < sample; i++) d.push(t[i] - t[i - 1]);
	if (!d.length) return 0;
	d.sort((a, b) => a - b);
	return quantileSorted(d, 0.5);
}

/**
 * What Shift + arrow jumps (`samples` samples), in the data's own time unit: "5 min" for 10 s data, "30 min" for
 * 1-minute data, "30 months" (with `monthsWord`) for monthly data.
 */
export function shiftStepText(t: number[], unit: TimeIndex['unit'], monthsWord = 'months', samples = 30, locale = 'en'): string {
	const step = medianStep(t) * samples;
	if (unit === 'mo') return `${formatTick(Math.round(step), locale)} ${monthsWord}`;
	const s = step * SECONDS[unit];
	if (s < 90) return `${formatTick(Math.round(s), locale)} s`;
	if (s < 5400) return `${formatTick(Math.round(s / 6) / 10, locale)} min`;
	return `${formatTick(Math.round(s / 360) / 10, locale)} h`;
}
