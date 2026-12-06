// DOM layer of the time-series chart: stacked canvas lanes on one time axis, off-bottom bands, events,
// forecast fan, crosshair readout across all lanes, brush zoom + reset, keyboard cursor.
import {
	type Band,
	type BandSpec,
	type Channel,
	type Threshold,
	type ForecastFan,
	type TimeSeriesJson,
	fanPolygons,
	flagRuns,
	formatElapsed,
	formatTime,
	dataDecimals,
	formatFixed,
	formatTick,
	formatValue,
	isGap,
	laneDomain,
	lowerBound,
	nearestIndex,
	niceTicks,
	offBottomBands,
	onBottomMask,
	resolveBands,
	segments,
	shiftStepText,
	thresholdValue,
	timeIncreasing,
	timeTicks,
	unitLabel,
} from './core.ts';

export interface ChartLabels {
	/** Axis title, e.g. "Time". */
	time: string;
	/** Suffix for clock times, e.g. "rig clock, no time zone". */
	clock: string;
	elapsed: string;
	/** Window start line; {start} is replaced by the start date and time. */
	start: string;
	noValue: string;
	unitNotStated: string;
	onBottom: string;
	offBottom: string;
	unknown: string;
	/** Legend for the shaded bands. */
	offBottomBand: string;
	reset: string;
	hint: string;
	ariaLabel: string;
	offScale: string;
	forecast: string;
	p10p90: string;
	p50: string;
	timeNotIncreasing: string;
	/** Word after a count of months (unit 'mo'), e.g. "months". */
	months?: string;
	/** Legend for excluded (greyed-out) spans when `excluded.label` is not given. */
	excluded?: string;
	/** Readout of a flag row (lane kind 'flags') when raised / not raised. */
	flagOn?: string;
	flagOff?: string;
}

export interface LaneSpec {
	/** Channel ids drawn in this lane on one shared scale. */
	channels: string[];
	/** Fixed scale; default is the data range of the lane's channels. */
	min?: number;
	max?: number;
	/** Values grow downward (depth). */
	invert?: boolean;
	/** Palette tokens ('c1'...'c8', 'ink', 'accent') or CSS colours, one per channel. */
	colors?: string[];
	/** Lane height relative to the others (default 1). */
	size?: number;
	/** 'flags': each channel is one row, shaded where its value is not 0 (alarm timelines). Default 'line'. */
	kind?: 'line' | 'flags';
	/** Horizontal lines with a label, e.g. an alarm limit or a mean (line lanes only). */
	thresholds?: Threshold[];
}

export interface ChartOptions {
	lanes?: LaneSpec[];
	/** Lane plot height in CSS px (phones get 70 %). */
	laneHeight?: number;
	/** Shaded bands; default: the off-bottom runs of data.on_bottom, or of `onBottom` below.
	 *  Bands with a `label` are named time windows (own colour, legend entry); `from`/`to` take times from data.events. */
	bands?: BandSpec[];
	/** Spans greyed out over the data, e.g. rows left out of an average. `offBottom` adds the off-bottom runs
	 *  (and then replaces the default off-bottom bands). */
	excluded?: { spans?: BandSpec[]; offBottom?: boolean; label?: string };
	/** Derive the on-bottom mask from two channels when data.on_bottom is absent. */
	onBottom?: { bit: string; hole: string; threshold?: number };
	forecast?: ForecastFan | null;
	labels?: Partial<ChartLabels>;
	/** Visible text per event kind, e.g. { slips_set: 'Slips set' }. */
	eventLabels?: Record<string, string>;
	/** BCP 47 locale for numbers, e.g. 'en' or 'es'. */
	locale?: string;
}

export interface ChartHandle {
	/** Zoom to [t0, t1] (time units of the data). */
	setRange(t0: number, t1: number): void;
	reset(): void;
	/** Put the crosshair at time t, or hide it. */
	setCursor(t: number | null): void;
	setForecast(fan: ForecastFan | null): void;
	destroy(): void;
}

const DEFAULT_LABELS: ChartLabels = {
	time: 'Time',
	clock: 'clock',
	elapsed: 'elapsed',
	start: 'Start {start}',
	noValue: 'no value',
	unitNotStated: 'unit not stated',
	onBottom: 'On bottom',
	offBottom: 'Off bottom',
	unknown: 'Unknown',
	offBottomBand: 'Bit off bottom',
	reset: 'Reset zoom',
	hint: 'Drag across the lanes to zoom. Keyboard: ← → move the cursor, + − zoom, 0 resets.',
	ariaLabel: 'Drilling channels over time.',
	offScale: 'off scale',
	forecast: 'Forecast',
	p10p90: 'P10–P90',
	p50: 'P50',
	timeNotIncreasing: 'Time is not increasing; the file cannot be shown',
	months: 'months',
	excluded: 'Excluded',
	flagOn: 'on',
	flagOff: 'off',
};

const TOKENS = new Set(['c1', 'c2', 'c3', 'c4', 'c5', 'c6', 'c7', 'c8', 'ink', 'accent', 'muted']);
const colorCss = (c: string) => (TOKENS.has(c) ? `var(--tsc-${c})` : c);

function html<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string): HTMLElementTagNameMap[K] {
	const el = document.createElement(tag);
	if (cls) el.className = cls;
	if (text !== undefined) el.textContent = text;
	return el;
}

interface Lane {
	spec: LaneSpec;
	channels: Channel[];
	colors: string[];
	min: number;
	max: number;
	clipped: boolean;
	el: HTMLDivElement;
	canvas: HTMLCanvasElement;
	values: HTMLSpanElement[];
	/** Decimals per channel for the readout (what the data carries). */
	digits: number[];
	flags: boolean;
	/** Resolved threshold lines (value found in the options or in data.stats). */
	marks: Array<{ value: number; tag: string; color: string; text: string }>;
}

export function createTimeSeriesChart(container: HTMLElement, data: TimeSeriesJson, options: ChartOptions = {}): ChartHandle {
	const L = { ...DEFAULT_LABELS, ...options.labels };
	const noop: ChartHandle = { setRange() {}, reset() {}, setCursor() {}, setForecast() {}, destroy() {} };
	const t = data.time.values;
	if (!timeIncreasing(t)) {
		const msg = html('p', 'tsc-error', L.timeNotIncreasing);
		msg.setAttribute('role', 'alert');
		container.replaceChildren(msg);
		return noop;
	}
	const unit = data.time.unit;
	const start = data.time.start_local;
	const byId = new Map(data.channels.map((c) => [c.id, c]));
	const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
	const locale = options.locale ?? 'en';
	const fmt = (v: number) => formatValue(v, locale);
	let fan: ForecastFan | null = options.forecast ?? null;

	// ---- on-bottom mask and bands ---------------------------------------------
	let mask: Array<number | null> | null = data.on_bottom?.values ?? null;
	if (!mask && options.onBottom) {
		const bit = byId.get(options.onBottom.bit);
		const hole = byId.get(options.onBottom.hole);
		if (bit && hole) mask = onBottomMask(bit.values, hole.values, options.onBottom.threshold ?? 0.5);
	}
	const events = data.events ?? [];
	const ex = options.excluded;
	const bands: Band[] = options.bands ? resolveBands(options.bands, events) : mask && !ex?.offBottom ? offBottomBands(t, mask) : [];
	const excluded: Band[] = [...(ex?.spans ? resolveBands(ex.spans, events) : []), ...(ex?.offBottom && mask ? offBottomBands(t, mask) : [])];
	const excludedLabel = ex?.label ?? L.excluded ?? '';

	// ---- lanes ------------------------------------------------------------------
	const specs: LaneSpec[] = options.lanes ?? data.channels.map((c) => ({ channels: [c.id] }));

	const root = html('div', 'tsc');
	root.style.setProperty('--tsc-lane-h', `${options.laneHeight ?? 56}px`);
	root.tabIndex = 0;
	root.setAttribute('role', 'group');
	root.setAttribute('aria-label', `${data.well.name}. ${L.ariaLabel}`);

	// toolbar: time readout, state, legend, reset
	const bar = html('div', 'tsc-bar');
	const timeOut = html('span', 'tsc-time');
	const stateOut = html('span', 'tsc-state');
	const eventOut = html('span', 'tsc-event');
	const legend = html('span', 'tsc-legend');
	const reset = html('button', 'tsc-reset', L.reset);
	reset.type = 'button';
	reset.disabled = true;
	bar.append(timeOut, stateOut, eventOut, legend, reset);

	const lanesEl = html('div', 'tsc-lanes');
	const lanes: Lane[] = [];
	let colorIndex = 0;
	specs.forEach((spec) => {
		const channels = spec.channels.map((id) => byId.get(id)).filter((c): c is Channel => !!c);
		if (!channels.length) return;
		const colors = channels.map((_, k) => colorCss(spec.colors?.[k] ?? `c${(colorIndex++ % 8) + 1}`));
		const el = html('div', 'tsc-lane');
		if (spec.size) el.style.setProperty('--tsc-size', String(spec.size));
		const head = html('div', 'tsc-lane-head');
		const values: HTMLSpanElement[] = [];
		for (const [k, c] of channels.entries()) {
			const chip = html('span', 'tsc-chip');
			chip.style.setProperty('--tsc-color', colors[k]);
			const name = html('span', 'tsc-name', c.label);
			if (c.description) name.title = c.description;
			const u = html('span', 'tsc-unit', unitLabel(c.unit, L.unitNotStated));
			if (!c.unit || !c.unit.trim()) u.classList.add('is-missing');
			const v = html('span', 'tsc-value', '');
			values.push(v);
			chip.append(html('span', 'tsc-swatch'), name, u, v);
			head.append(chip);
		}
		const flags = spec.kind === 'flags';
		const marks: Lane['marks'] = [];
		if (!flags) {
			const u0 = channels[0].unit && channels[0].unit.trim() ? ` ${channels[0].unit}` : '';
			for (const th of spec.thresholds ?? []) {
				const value = thresholdValue(th, data.stats);
				if (value === null) continue;
				const color = colorCss(th.color ?? 'ink');
				const tag = formatTick(value, locale);
				const label = th.label ?? '';
				const text = th.showValue === false ? label : `${label}${label ? ': ' : ''}${tag}${u0}`;
				marks.push({ value, tag, color, text });
				const key = html('span', 'tsc-mark');
				key.style.setProperty('--tsc-color', color);
				key.append(html('span', 'tsc-mark-swatch'), document.createTextNode(text));
				head.append(key);
			}
		}
		const scale = html('span', 'tsc-scale');
		head.append(scale);
		const canvas = html('canvas', 'tsc-canvas');
		canvas.setAttribute('aria-hidden', 'true');
		el.append(head, canvas);
		if (flags) el.classList.add('is-flags');
		lanesEl.append(el);
		lanes.push({ spec, channels, colors, min: 0, max: 1, clipped: false, el, canvas, values, digits: channels.map((c) => dataDecimals(c.values)), flags, marks });
	});

	// Lane scales follow the visible window (zooming in rescales each lane), unless the lane fixes min/max.
	let domainKey = '';
	function computeDomains(i0: number, i1: number) {
		const key = `${i0}:${i1}:${fan ? fan.t.length : 0}`;
		if (key === domainKey) return;
		domainKey = key;
		for (const lane of lanes) {
			if (lane.flags) continue;
			const extra: number[] = lane.marks.map((m) => m.value);
			if (fan && lane.channels.some((c) => c.id === fan!.channel)) {
				fan.t.forEach((ft, j) => {
					if (ft < view.t0 || ft > view.t1) return;
					for (const s of [fan!.p10, fan!.p50, fan!.p90]) if (!isGap(s[j])) extra.push(s[j] as number);
				});
			}
			const d = laneDomain(
				lane.channels.map((c) => c.values.slice(i0, i1 + 1)),
				extra,
			);
			lane.min = lane.spec.min ?? d.min;
			lane.max = lane.spec.max ?? d.max;
			lane.clipped = d.clipped && lane.spec.min === undefined && lane.spec.max === undefined;
			const scaleEl = lane.el.querySelector('.tsc-scale') as HTMLElement;
			// top-to-bottom for depth-like lanes, bottom-to-top otherwise
			scaleEl.textContent = lane.spec.invert ? `${fmt(lane.min)} ↓ ${fmt(lane.max)}` : `${fmt(lane.min)} – ${fmt(lane.max)}`;
		}
	}

	// axis, crosshair, brush
	const axis = html('div', 'tsc-axis');
	axis.setAttribute('aria-hidden', 'true');
	const cross = html('div', 'tsc-cross');
	cross.hidden = true;
	const brush = html('div', 'tsc-brush');
	brush.hidden = true;
	lanesEl.append(cross, brush);

	const foot = html('div', 'tsc-foot');
	const startNote = html('span', 'tsc-start');
	if (start && unit !== 'mo') startNote.textContent = L.start.replace('{start}', start.replace('T', ' ').slice(0, 16));
	const hint = html('span', 'tsc-hint', L.hint.replace('{shift}', shiftStepText(t, unit, L.months, 30, locale)));
	hint.id = `tsc-hint-${Math.random().toString(36).slice(2, 8)}`;
	root.setAttribute('aria-describedby', hint.id);
	foot.append(startNote, hint);
	const live = html('div', 'tsc-sr');
	live.setAttribute('aria-live', 'polite');

	root.append(bar, lanesEl, axis, foot, live);
	container.replaceChildren(root);

	function buildLegend() {
		legend.replaceChildren();
		if (bands.some((b) => b.label === undefined)) {
			const b = html('span', 'tsc-key tsc-key-band');
			b.append(html('span', 'tsc-key-swatch'), document.createTextNode(L.offBottomBand));
			legend.append(b);
		}
		const named = new Map<string, string>();
		for (const b of bands) if (b.label !== undefined && !named.has(b.label)) named.set(b.label, colorCss(b.color ?? 'accent'));
		for (const [label, color] of named) {
			const k = html('span', 'tsc-key tsc-key-window');
			k.style.setProperty('--tsc-color', color);
			k.append(html('span', 'tsc-key-swatch'), document.createTextNode(label));
			legend.append(k);
		}
		if (excluded.length) {
			const k = html('span', 'tsc-key tsc-key-excluded');
			k.append(html('span', 'tsc-key-swatch'), document.createTextNode(excludedLabel));
			legend.append(k);
		}
		if (fan) {
			const f = html('span', 'tsc-key tsc-key-fan');
			f.append(html('span', 'tsc-key-swatch'), document.createTextNode(`${L.forecast} ${L.p10p90} · ${L.p50}`));
			legend.append(f);
		}
	}

	// ---- time domain and view -------------------------------------------------
	let full = { t0: t[0], t1: t[t.length - 1] };
	let steps = t.slice(); // cursor stops: data samples, then forecast times past the data
	function computeTime() {
		const last = t[t.length - 1];
		const extraT = fan ? fan.t.filter((x) => x > last) : [];
		steps = t.concat(extraT);
		full = { t0: t[0], t1: Math.max(last, ...(extraT.length ? [extraT[extraT.length - 1]] : [])) };
	}
	computeTime();
	buildLegend();
	let view = { ...full };
	const minSpan = () => Math.max((t[t.length - 1] - t[0]) / Math.max(1, t.length - 1), 1e-9) * 12;

	const width = () => lanesEl.clientWidth;
	const xOf = (x: number) => ((x - view.t0) / (view.t1 - view.t0 || 1)) * width();
	const tOf = (px: number) => view.t0 + (px / (width() || 1)) * (view.t1 - view.t0);

	// ---- drawing ----------------------------------------------------------------
	const probe = html('span');
	probe.style.cssText = 'position:absolute;visibility:hidden;pointer-events:none';
	function resolve(css: string): string {
		probe.style.color = '';
		probe.style.color = css;
		return getComputedStyle(probe).color;
	}

	function drawAxis(ticks: number[]) {
		axis.replaceChildren();
		const w = width();
		for (const tk of ticks) {
			const x = xOf(tk);
			if (x < 0 || x > w) continue;
			const lab = html('span', 'tsc-tick', formatTime(tk, unit, start));
			lab.style.left = `${x}px`;
			if (x < 24) lab.classList.add('is-first');
			else if (x > w - 24) lab.classList.add('is-last');
			axis.append(lab);
		}
		for (const e of data.events ?? []) {
			const x = xOf(e.t);
			if (x < 0 || x > w) continue;
			const m = html('span', 'tsc-event-mark');
			m.style.left = `${x}px`;
			m.title = options.eventLabels?.[e.kind] ?? e.label ?? e.kind;
			axis.append(m);
		}
	}

	function draw() {
		root.append(probe);
		const dpr = window.devicePixelRatio || 1;
		const w = width();
		const grid = resolve('var(--tsc-grid)');
		const band = resolve('var(--tsc-band)');
		const muted = resolve('var(--tsc-muted)');
		const eventColor = resolve('var(--tsc-event)');
		const font = getComputedStyle(root).fontFamily;
		const maxTicks = Math.max(2, Math.floor(w / 75));
		const ticks = timeTicks(view.t0, view.t1, unit, maxTicks, start);
		const i0 = Math.max(0, lowerBound(t, view.t0) - 1);
		const i1 = Math.min(t.length - 1, lowerBound(t, view.t1) + 1);
		computeDomains(i0, i1);
		const paper = resolve('var(--tsc-paper)');
		const snap = (v: number) => (Math.round(v * dpr) + 0.5) / dpr;
		for (const lane of lanes) {
			const H = lane.canvas.clientHeight;
			if (w <= 0 || H <= 0) continue;
			lane.canvas.width = Math.round(w * dpr);
			lane.canvas.height = Math.round(H * dpr);
			const ctx = lane.canvas.getContext('2d');
			if (!ctx) continue;
			ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
			ctx.clearRect(0, 0, w, H);
			const pad = 3;
			const span = lane.max - lane.min || 1;
			const yOf = (v: number) => {
				const f = (v - lane.min) / span;
				return lane.spec.invert ? pad + f * (H - 2 * pad) : H - pad - f * (H - 2 * pad);
			};
			// off-bottom bands (grey) and labelled time windows (tinted)
			for (const b of bands) {
				if (b.t1 < view.t0 || b.t0 > view.t1) continue;
				const x0 = Math.max(0, xOf(b.t0));
				const x1 = Math.min(w, xOf(b.t1));
				if (b.label === undefined) ctx.fillStyle = band;
				else {
					ctx.fillStyle = resolve(colorCss(b.color ?? 'accent'));
					ctx.globalAlpha = 0.14;
				}
				ctx.fillRect(x0, 0, Math.max(1 / dpr, x1 - x0), H);
				ctx.globalAlpha = 1;
			}
			// grid
			ctx.lineWidth = 1 / dpr;
			ctx.strokeStyle = grid;
			ctx.beginPath();
			const vTicks = lane.flags ? [] : niceTicks(lane.min, lane.max, H < 50 ? 2 : 3);
			for (const v of vTicks) {
				const y = snap(yOf(v));
				ctx.moveTo(0, y);
				ctx.lineTo(w, y);
			}
			for (const tk of ticks) {
				const x = snap(xOf(tk));
				ctx.moveTo(x, 0);
				ctx.lineTo(x, H);
			}
			ctx.stroke();
			ctx.font = `10px ${font}`;
			ctx.textBaseline = 'middle';
			for (const v of vTicks) {
				const y = yOf(v);
				if (y < 7 || y > H - 7) continue;
				const label = formatTick(v, locale);
				ctx.globalAlpha = 0.75;
				ctx.fillStyle = paper;
				ctx.fillRect(1, y - 6, ctx.measureText(label).width + 4, 12);
				ctx.globalAlpha = 1;
				ctx.fillStyle = muted;
				ctx.fillText(label, 3, y);
			}
			// events
			ctx.strokeStyle = eventColor;
			ctx.setLineDash([3, 3]);
			ctx.beginPath();
			for (const e of data.events ?? []) {
				const x = xOf(e.t);
				if (x < 0 || x > w) continue;
				ctx.moveTo(snap(x), 0);
				ctx.lineTo(snap(x), H);
			}
			ctx.stroke();
			ctx.setLineDash([]);
			// forecast fan
			lane.channels.forEach((c, k) => {
				if (!fan || fan.channel !== c.id) return;
				const color = resolve(lane.colors[k]);
				ctx.fillStyle = color;
				ctx.globalAlpha = 0.2;
				for (const poly of fanPolygons(fan, xOf, yOf)) {
					ctx.beginPath();
					poly.forEach(([x, y], n) => (n ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
					ctx.closePath();
					ctx.fill();
				}
				ctx.globalAlpha = 1;
				ctx.strokeStyle = color;
				ctx.lineWidth = 1.25;
				ctx.setLineDash([5, 3]);
				ctx.beginPath();
				for (const seg of segments(fan.t, fan.p50, xOf, yOf)) seg.forEach(([x, y], n) => (n ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
				ctx.stroke();
				ctx.setLineDash([]);
			});
			// flag rows: one row per channel, a filled bar wherever the flag is raised, the row name above it
			if (lane.flags) {
				const rowH = H / lane.channels.length;
				const nameH = rowH >= 20 ? 11 : 0;
				lane.channels.forEach((c, k) => {
					const color = resolve(lane.colors[k]);
					const top = k * rowH;
					const barTop = top + nameH + 2;
					const barH = Math.max(3, rowH - nameH - 4);
					ctx.fillStyle = grid;
					ctx.fillRect(0, snap(barTop + barH), w, 1 / dpr);
					ctx.fillStyle = color;
					for (const r of flagRuns(t, c.values)) {
						if (r.t1 < view.t0 || r.t0 > view.t1) continue;
						const x0 = Math.max(0, xOf(r.t0));
						const x1 = Math.min(w, xOf(r.t1));
						ctx.fillRect(x0, barTop, Math.max(2, x1 - x0), barH);
					}
					if (nameH) {
						ctx.font = `10px ${font}`;
						ctx.textBaseline = 'top';
						ctx.fillText(c.label, 3, top + 1);
					}
				});
			}
			// series: one subpath per run of real samples, so gaps stay gaps
			if (!lane.flags) lane.channels.forEach((c, k) => {
				const color = resolve(lane.colors[k]);
				ctx.strokeStyle = color;
				ctx.fillStyle = color;
				ctx.lineWidth = 1.25;
				ctx.lineJoin = 'round';
				ctx.beginPath();
				for (const seg of segments(t, c.values, xOf, yOf, i0, i1)) {
					if (seg.length === 1) {
						ctx.fillRect(seg[0][0] - 1, seg[0][1] - 1, 2, 2);
						continue;
					}
					seg.forEach(([x, y], n) => (n ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
				}
				ctx.stroke();
			});
			// excluded spans: the data underneath is greyed out and hatched
			for (const b of excluded) {
				if (b.t1 < view.t0 || b.t0 > view.t1) continue;
				const x0 = Math.max(0, xOf(b.t0));
				const x1 = Math.min(w, xOf(b.t1));
				const bw = Math.max(1 / dpr, x1 - x0);
				ctx.globalAlpha = 0.6;
				ctx.fillStyle = paper;
				ctx.fillRect(x0, 0, bw, H);
				ctx.globalAlpha = 1;
				ctx.fillStyle = band;
				ctx.fillRect(x0, 0, bw, H);
				ctx.save();
				ctx.beginPath();
				ctx.rect(x0, 0, bw, H);
				ctx.clip();
				ctx.strokeStyle = muted;
				ctx.globalAlpha = 0.35;
				ctx.lineWidth = 1 / dpr;
				ctx.beginPath();
				for (let hx = Math.floor((x0 - H) / 6) * 6; hx < x1; hx += 6) {
					ctx.moveTo(hx, H);
					ctx.lineTo(hx + H, 0);
				}
				ctx.stroke();
				ctx.restore();
			}
			// threshold lines, with the value tagged at the right end (tags that would overlap step to the left)
			const placed: Array<{ x0: number; ty: number }> = [];
			for (const m of lane.marks) {
				const y = snap(yOf(m.value));
				if (y < 0 || y > H) continue;
				const color = resolve(m.color);
				ctx.strokeStyle = color;
				ctx.lineWidth = 1.5;
				ctx.setLineDash([6, 4]);
				ctx.beginPath();
				ctx.moveTo(0, y);
				ctx.lineTo(w, y);
				ctx.stroke();
				ctx.setLineDash([]);
				ctx.font = `bold 10px ${font}`;
				ctx.textBaseline = 'middle';
				const tw = ctx.measureText(m.tag).width;
				const ty = Math.min(Math.max(y, 7), H - 7);
				let right = w - 2;
				for (const p of placed) if (Math.abs(p.ty - ty) < 13) right = Math.min(right, p.x0 - 4);
				const x0 = right - tw - 6;
				placed.push({ x0, ty });
				ctx.fillStyle = paper;
				ctx.fillRect(x0, ty - 6, tw + 6, 12);
				ctx.strokeStyle = color;
				ctx.lineWidth = 1;
				ctx.strokeRect(x0 + 0.5, ty - 5.5, tw + 5, 11);
				ctx.fillStyle = color;
				ctx.fillText(m.tag, x0 + 3, ty);
			}
			// labelled windows: the name inside the band in the first lane, when it fits
			if (lane === lanes[0]) {
				ctx.font = `10px ${font}`;
				ctx.textBaseline = 'top';
				for (const b of bands) {
					if (b.label === undefined || b.t1 < view.t0 || b.t0 > view.t1) continue;
					const x0 = Math.max(0, xOf(b.t0));
					const x1 = Math.min(w, xOf(b.t1));
					if (x1 - x0 < ctx.measureText(b.label).width + 8) continue;
					ctx.fillStyle = resolve(colorCss(b.color ?? 'accent'));
					ctx.fillText(b.label, x0 + 4, 3);
				}
			}
		}
		drawAxis(ticks);
		probe.remove();
		reset.disabled = view.t0 <= full.t0 && view.t1 >= full.t1;
		if (cursor >= 0) placeCursor();
	}

	let frame = 0;
	const redraw = () => {
		cancelAnimationFrame(frame);
		frame = requestAnimationFrame(draw);
	};

	// ---- zoom -------------------------------------------------------------------
	let anim = 0;
	function clampRange(a: number, b: number) {
		let t0 = Math.min(a, b);
		let t1 = Math.max(a, b);
		const ms = minSpan();
		if (t1 - t0 < ms) {
			const mid = (t0 + t1) / 2;
			t0 = mid - ms / 2;
			t1 = mid + ms / 2;
		}
		const span = Math.min(t1 - t0, full.t1 - full.t0);
		if (t0 < full.t0) (t0 = full.t0), (t1 = t0 + span);
		if (t1 > full.t1) (t1 = full.t1), (t0 = t1 - span);
		return { t0, t1 };
	}
	function zoomTo(a: number, b: number) {
		const target = clampRange(a, b);
		cancelAnimationFrame(anim);
		if (reduceMotion.matches) {
			view = target;
			draw();
			return;
		}
		const from = { ...view };
		const t0 = performance.now();
		const D = 180;
		const step = (now: number) => {
			const k = Math.min(1, (now - t0) / D);
			const e = 1 - (1 - k) ** 3;
			view = { t0: from.t0 + (target.t0 - from.t0) * e, t1: from.t1 + (target.t1 - from.t1) * e };
			draw();
			if (k < 1) anim = requestAnimationFrame(step);
		};
		anim = requestAnimationFrame(step);
	}
	function zoomBy(factor: number) {
		const center = cursor >= 0 ? steps[cursor] : (view.t0 + view.t1) / 2;
		const half = ((view.t1 - view.t0) * factor) / 2;
		zoomTo(center - half, center + half);
	}
	reset.addEventListener('click', () => zoomTo(full.t0, full.t1));

	// ---- cursor and readout -----------------------------------------------------
	let cursor = -1;
	function fanAt(x: number): { p10: number | null; p50: number | null; p90: number | null } | null {
		if (!fan || !fan.t.length) return null;
		const j = nearestIndex(fan.t, x);
		if (Math.abs(fan.t[j] - x) > 1e-9) return null;
		return { p10: fan.p10[j], p50: fan.p50[j], p90: fan.p90[j] };
	}
	function placeCursor() {
		const x = xOf(steps[cursor]);
		const visible = x >= 0 && x <= width();
		cross.hidden = !visible;
		cross.style.left = `${x}px`;
	}
	function show(i: number, announce: boolean) {
		cursor = i;
		if (i < 0) {
			cross.hidden = true;
			timeOut.textContent = '';
			stateOut.textContent = '';
			stateOut.className = 'tsc-state';
			eventOut.textContent = '';
			for (const lane of lanes) for (const v of lane.values) (v.textContent = ''), v.classList.remove('is-off', 'is-null');
			return;
		}
		const x = steps[i];
		const inData = i < t.length;
		placeCursor();
		const clock = formatTime(x, unit, start, true);
		if (unit === 'mo') timeOut.textContent = `${clock} · ${formatElapsed(x - t[0], unit)} ${L.months}`;
		else timeOut.textContent = start ? `${clock} (${L.clock}) · ${formatElapsed(x - t[0], unit)} ${L.elapsed}` : clock;
		const m = inData && mask ? mask[i] : null;
		stateOut.textContent = mask ? (m === 1 ? L.onBottom : m === 0 ? L.offBottom : L.unknown) : '';
		stateOut.className = `tsc-state ${m === 0 ? 'is-off' : m === 1 ? 'is-on' : ''}`;
		const active = events.filter((e) => x >= e.t && x <= e.t + (e.duration ?? 0));
		const inWindows = bands.filter((b) => b.label !== undefined && x >= b.t0 && x <= b.t1).map((b) => b.label as string);
		eventOut.textContent = [...active.map((e) => options.eventLabels?.[e.kind] ?? e.label ?? e.kind), ...inWindows].join(', ');
		const spoken: string[] = [];
		const f = fanAt(x);
		for (const lane of lanes) {
			lane.channels.forEach((c, k) => {
				const el = lane.values[k];
				const u = unitLabel(c.unit, L.unitNotStated);
				let text: string;
				el.classList.remove('is-off', 'is-null');
				if (fan && f && fan.channel === c.id && !inData) {
					const p = (v: number | null) => (isGap(v) ? L.noValue : fmt(v as number));
					text = `${L.p50} ${p(f.p50)} (${p(f.p10)}–${p(f.p90)})`;
				} else {
					const v = inData ? c.values[i] : null;
					if (isGap(v)) {
						text = L.noValue;
						el.classList.add('is-null');
					} else if (lane.flags) {
						text = v === 0 ? (L.flagOff ?? '0') : (L.flagOn ?? '1');
						if (v === 0) el.classList.add('is-null');
					} else {
						text = formatFixed(v as number, lane.digits[k], locale);
						if ((v as number) < lane.min || (v as number) > lane.max) {
							text += ` (${L.offScale})`;
							el.classList.add('is-off');
						}
					}
				}
				el.textContent = text;
				spoken.push(`${c.label} ${text} ${u}`);
			});
		}
		if (announce) live.textContent = `${timeOut.textContent}. ${stateOut.textContent}. ${spoken.join(', ')}`;
	}

	function keepVisible(i: number) {
		const x = steps[i];
		if (x >= view.t0 && x <= view.t1) return;
		const span = view.t1 - view.t0;
		const a = x < view.t0 ? x - span * 0.1 : x - span * 0.9;
		view = clampRange(a, a + span);
		draw();
	}

	// pointer: hover = crosshair; drag = brush zoom; double-click = reset
	let dragFrom: number | null = null;
	let dragging = false;
	const localX = (e: PointerEvent) => Math.min(Math.max(e.clientX - lanesEl.getBoundingClientRect().left, 0), width());
	function onDown(e: PointerEvent) {
		if (e.button !== 0) return;
		dragFrom = localX(e);
		dragging = false;
		lanesEl.setPointerCapture(e.pointerId);
	}
	function onMove(e: PointerEvent) {
		const x = localX(e);
		if (dragFrom !== null && Math.abs(x - dragFrom) > 4) dragging = true;
		if (dragging && dragFrom !== null) {
			brush.hidden = false;
			brush.style.left = `${Math.min(x, dragFrom)}px`;
			brush.style.width = `${Math.abs(x - dragFrom)}px`;
		}
		show(nearestIndex(steps, tOf(x)), false);
	}
	function onUp(e: PointerEvent) {
		if (dragFrom === null) return;
		const x = localX(e);
		if (dragging && Math.abs(x - dragFrom) > 6) zoomTo(tOf(dragFrom), tOf(x));
		dragFrom = null;
		dragging = false;
		brush.hidden = true;
		if (lanesEl.hasPointerCapture(e.pointerId)) lanesEl.releasePointerCapture(e.pointerId);
	}
	function onLeave() {
		if (dragFrom === null && document.activeElement !== root) show(-1, false);
	}
	function onDbl() {
		zoomTo(full.t0, full.t1);
	}
	function onKey(e: KeyboardEvent) {
		if (e.target !== root) return;
		const big = e.shiftKey ? 30 : 1;
		const page = Math.max(1, lowerBound(steps, view.t1) - lowerBound(steps, view.t0)) / 10;
		let i = cursor < 0 ? lowerBound(steps, view.t0) : cursor;
		if (e.key === 'ArrowRight') i += big;
		else if (e.key === 'ArrowLeft') i -= big;
		else if (e.key === 'PageDown') i += Math.round(page);
		else if (e.key === 'PageUp') i -= Math.round(page);
		else if (e.key === 'Home') i = 0;
		else if (e.key === 'End') i = steps.length - 1;
		else if (e.key === '+' || e.key === '=') return e.preventDefault(), zoomBy(0.5);
		else if (e.key === '-' || e.key === '_') return e.preventDefault(), zoomBy(2);
		else if (e.key === '0') return e.preventDefault(), zoomTo(full.t0, full.t1);
		else if (e.key === 'Escape') return show(-1, false);
		else return;
		e.preventDefault();
		i = Math.min(Math.max(i, 0), steps.length - 1);
		keepVisible(i);
		show(i, true);
	}
	function onBlur() {
		show(-1, false);
	}
	lanesEl.addEventListener('pointerdown', onDown);
	lanesEl.addEventListener('pointermove', onMove);
	lanesEl.addEventListener('pointerup', onUp);
	lanesEl.addEventListener('pointercancel', onUp);
	lanesEl.addEventListener('pointerleave', onLeave);
	lanesEl.addEventListener('dblclick', onDbl);
	root.addEventListener('keydown', onKey);
	root.addEventListener('blur', onBlur);

	// redraw on resize, devicePixelRatio change and light/dark switch
	const ro = new ResizeObserver(redraw);
	ro.observe(lanesEl);
	const themeObserver = new MutationObserver(redraw);
	themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'class'] });
	const schemeQuery = window.matchMedia('(prefers-color-scheme: dark)');
	schemeQuery.addEventListener('change', redraw);
	let dprQuery: MediaQueryList | null = null;
	function onDpr() {
		watchDpr();
		redraw();
	}
	function watchDpr() {
		dprQuery?.removeEventListener('change', onDpr);
		dprQuery = window.matchMedia(`(resolution: ${window.devicePixelRatio}dppx)`);
		dprQuery.addEventListener('change', onDpr);
	}
	watchDpr();
	draw();

	return {
		setRange(a, b) {
			zoomTo(a, b);
		},
		reset() {
			zoomTo(full.t0, full.t1);
		},
		setCursor(x) {
			show(x === null ? -1 : nearestIndex(steps, x), false);
		},
		setForecast(f) {
			const wasFull = view.t0 <= full.t0 && view.t1 >= full.t1;
			fan = f;
			domainKey = '';
			computeTime();
			buildLegend();
			view = wasFull ? { ...full } : clampRange(view.t0, view.t1);
			draw();
		},
		destroy() {
			cancelAnimationFrame(frame);
			cancelAnimationFrame(anim);
			ro.disconnect();
			themeObserver.disconnect();
			schemeQuery.removeEventListener('change', redraw);
			dprQuery?.removeEventListener('change', onDpr);
			root.remove();
		},
	};
}

