// DOM layer of the log track viewer: canvas tracks (crisp 1 px lines at devicePixelRatio),
// SVG depth axis, hover / keyboard readout. With a `display` block (README, "Display options")
// it also draws categorical tracks, a mismatch strip, P10-P90 bands, shaded intervals with
// labels, a legend and track-group switches. Without one, the DOM is the original viewer's.
import {
	type CurveData,
	type CurveStyle,
	type DisplaySpec,
	type IntervalSeverity,
	type LogsJson,
	type ResolvedDisplay,
	type ResolvedInterval,
	type ResolvedTrack,
	type TrackSpec,
	assignLanes,
	bandPosition,
	bandStats,
	categoricalBlocks,
	defaultTracks,
	depthsIncreasing,
	drawableRuns,
	fill,
	formatValue,
	intervalSpansForTrack,
	isNull,
	layoutLabels,
	logTicks,
	makeScale,
	mismatchValues,
	nearestIndex,
	niceTicks,
	percent,
	resolveDisplay,
	unitLabel,
	withDescriptions,
} from './core.ts';

export interface ViewerLabels {
	depth: string;
	reference: string;
	noValue: string;
	noUnit: string;
	linear: string;
	log: string;
	ariaLabel: string;
	outOfRange: string;
	depthNotIncreasing: string;
	// display options
	tracks: string;
	legend: string;
	noClass: string;
	match: string;
	differs: string;
	mismatchCount: string;
	band: string;
	median: string;
	measured: string;
	outOfBand: string;
	outOfBandCount: string;
	severityError: string;
	severityWarning: string;
	severityInfo: string;
	severityContext: string;
}

export interface ViewerOptions {
	tracks?: TrackSpec[];
	/** Plot height in CSS pixels. */
	height?: number;
	labels?: Partial<ViewerLabels>;
	/** Display options; overrides the file's own `display` block. */
	display?: DisplaySpec;
	/** Language of the strings in the display block ("en", "es"). */
	lang?: string;
	/** Curve descriptions by mnemonic, replacing the file's `description` in the tooltips (e.g. the Spanish page). */
	descriptions?: Record<string, string>;
}

export interface ViewerHandle {
	setCursor(depth: number | null): void;
	destroy(): void;
}

const DEFAULT_LABELS: ViewerLabels = {
	depth: 'Depth',
	reference: 'Ref.',
	noValue: 'null',
	noUnit: 'no unit',
	linear: 'linear',
	log: 'log',
	ariaLabel: 'Well logs by depth. Use the arrow keys to move the depth cursor.',
	outOfRange: 'off scale',
	depthNotIncreasing: 'Depth is not increasing; the file cannot be shown',
	tracks: 'Tracks',
	legend: 'Legend',
	noClass: 'unknown class',
	match: 'matches',
	differs: 'differs',
	mismatchCount: '{n} of {total} samples differ ({pct})',
	band: 'P10–P90 band',
	median: 'P50',
	measured: 'measured',
	outOfBand: 'outside the band',
	outOfBandCount: '{n} of {total} samples outside the band ({pct})',
	severityError: 'Error',
	severityWarning: 'Warning',
	severityInfo: 'Note',
	severityContext: 'Context',
};

const SVG = 'http://www.w3.org/2000/svg';
const FAMILIES = new Set(['gr', 'res', 'neu', 'den', 'son', 'other', 'band']);

function svg<K extends keyof SVGElementTagNameMap>(tag: K, attrs: Record<string, string | number> = {}): SVGElementTagNameMap[K] {
	const el = document.createElementNS(SVG, tag);
	for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
	return el;
}

function html<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string): HTMLElementTagNameMap[K] {
	const el = document.createElement(tag);
	if (cls) el.className = cls;
	if (text !== undefined) el.textContent = text;
	return el;
}

/** CSS colour for a curve: a family token (--ltv-gr, --ltv-res, ...) or a literal colour. */
function colorOf(style: CurveStyle): string {
	const c = style.color ?? 'other';
	return FAMILIES.has(c) ? `var(--ltv-${c})` : c;
}

const severityColor = (s: IntervalSeverity) => `var(--ltv-int-${s})`;

const scaleLabel = (v: number) => String(Number(v.toPrecision(4)));

export function createLogTrackViewer(container: HTMLElement, data: LogsJson, options: ViewerOptions = {}): ViewerHandle {
	if (options.descriptions) data = withDescriptions(data, options.descriptions);
	const L = { ...DEFAULT_LABELS, ...options.labels };
	const H = options.height ?? 640;
	if (!depthsIncreasing(data.depth.values)) {
		const msg = html('p', 'ltv-error', L.depthNotIncreasing);
		msg.setAttribute('role', 'alert');
		container.replaceChildren(msg);
		return { setCursor() {}, destroy() {} };
	}
	const display = options.display ?? data.display;
	if (!display) return renderGrid(container, data, options.tracks ?? defaultTracks(data), L, H, null);

	// ---- display options: legend + group switches around the grid -----------------------
	const resolved = resolveDisplay(data, display, options.lang ?? 'en');
	const visible = new Map(resolved.groups.map((g) => [g.id, g.visible]));
	const wrap = html('div', 'ltv-x');
	const mount = html('div', 'ltv-x-mount');
	let grid: ViewerHandle | null = null;

	if (resolved.groups.length) {
		const bar = html('div', 'ltv-x-bar');
		bar.setAttribute('role', 'group');
		bar.setAttribute('aria-label', L.tracks);
		bar.append(html('span', 'ltv-x-bar-title', L.tracks));
		for (const g of resolved.groups) {
			if (!g.count) continue;
			const lab = html('label', 'ltv-x-toggle');
			const box = html('input');
			box.type = 'checkbox';
			box.checked = g.visible;
			box.addEventListener('change', () => {
				visible.set(g.id, box.checked);
				render();
			});
			lab.append(box, html('span', undefined, g.label));
			bar.append(lab);
		}
		wrap.append(bar);
	}
	const legend = html('div', 'ltv-legend');
	legend.setAttribute('role', 'list');
	legend.setAttribute('aria-label', L.legend);
	wrap.append(legend, mount);

	function render() {
		grid?.destroy();
		const tracks = resolved.tracks.filter((t) => !t.group || visible.get(t.group));
		buildLegend(legend, data, tracks, resolved, L);
		legend.hidden = legend.childElementCount === 0;
		grid = renderGrid(mount, data, tracks, L, H, resolved);
	}
	container.replaceChildren(wrap);
	render();

	return {
		setCursor(depth) {
			grid?.setCursor(depth);
		},
		destroy() {
			grid?.destroy();
			wrap.remove();
		},
	};
}

function legendItem(text: string, swatch: string, kind: 'block' | 'line' | 'dashed' | 'dot' | 'shade' = 'block'): HTMLElement {
	const li = html('div', 'ltv-legend-item');
	li.setAttribute('role', 'listitem');
	const sw = html('span', `ltv-swatch is-${kind}`);
	sw.style.setProperty('--ltv-color', swatch);
	sw.setAttribute('aria-hidden', 'true');
	li.append(sw, html('span', undefined, text));
	return li;
}

/** Legend for the tracks on show: class names with colours, mismatch share, band parts, interval kinds. */
function buildLegend(legend: HTMLElement, data: LogsJson, tracks: ResolvedTrack[], resolved: ResolvedDisplay, L: ViewerLabels) {
	legend.replaceChildren();
	const byName = new Map(data.curves.map((c) => [c.mnemonic.toUpperCase(), c]));
	const values = (m: string) => byName.get(m.toUpperCase())?.values ?? [];
	// classes present in any categorical track shown, in class order
	const present = new Map<number, { name: string; color: string }>();
	for (const t of tracks) {
		if (t.kind !== 'categorical' || !t.source) continue;
		const classes = new Map((t.classes ?? []).map((c) => [c.value, c]));
		for (const v of values(t.source[0])) {
			if (isNull(v, data.null_value) || present.has(v as number)) continue;
			const c = classes.get(v as number);
			present.set(v as number, c ? { name: c.name, color: c.color } : { name: `${L.noClass} ${v}`, color: 'var(--ltv-other)' });
		}
	}
	for (const [, c] of [...present].sort((a, b) => a[0] - b[0])) legend.append(legendItem(c.name, c.color));
	for (const t of tracks) {
		if (t.kind === 'mismatch' && t.source) {
			const mm = mismatchValues(values(t.source[0]), values(t.source[1]), data.null_value);
			const total = mm.filter((v) => v !== null).length;
			const n = mm.filter((v) => v === 1).length;
			const what = L.differs.charAt(0).toUpperCase() + L.differs.slice(1);
			legend.append(legendItem(`${what}: ${fill(L.mismatchCount, { n, total, pct: percent(n, total) })}`, 'var(--ltv-mismatch)'));
		}
		if (t.kind === 'band' && t.band) {
			const b = t.band;
			legend.append(legendItem(L.band, 'var(--ltv-band)', 'shade'));
			if (b.mid) legend.append(legendItem(`${L.median} (${b.mid})`, 'var(--ltv-band)', 'dashed'));
			if (b.measured) {
				const m = t.curves.find((c) => c.mnemonic === b.measured);
				legend.append(legendItem(`${b.measured} ${L.measured}`, m ? colorOf(m) : 'var(--ltv-other)', 'line'));
				const s = bandStats(values(b.measured), values(b.low), values(b.high), data.null_value);
				legend.append(legendItem(fill(L.outOfBandCount, { n: s.outside, total: s.n, pct: percent(s.outside, s.n) }), 'var(--ltv-oob)', 'dot'));
			}
		}
	}
	const sevText: Record<IntervalSeverity, string> = {
		error: L.severityError,
		warning: L.severityWarning,
		info: L.severityInfo,
		context: L.severityContext,
	};
	const sevs = new Set(resolved.intervals.map((i) => i.severity));
	for (const s of ['error', 'warning', 'info', 'context'] as IntervalSeverity[]) {
		if (sevs.has(s)) legend.append(legendItem(sevText[s], severityColor(s), 'shade'));
	}
}

function renderGrid(
	container: HTMLElement,
	data: LogsJson,
	tracks: ResolvedTrack[],
	L: ViewerLabels,
	H: number,
	ext: ResolvedDisplay | null,
): ViewerHandle {
	const nullValue = data.null_value;
	const depths = data.depth.values;
	const finiteDepths = depths.filter((d) => Number.isFinite(d));
	const dMin = Math.min(...finiteDepths);
	const dMax = Math.max(...finiteDepths);
	const yOf = (d: number) => ((d - dMin) / (dMax - dMin || 1)) * H;
	const dOf = (y: number) => dMin + (y / H) * (dMax - dMin);
	const depthUnit = unitLabel(data.depth.unit, L.noUnit);
	const curveByName = new Map<string, CurveData>();
	for (const c of data.curves) curveByName.set(c.mnemonic.toUpperCase(), c);
	const valuesOf = (m: string) => curveByName.get(m.toUpperCase())?.values ?? [];
	const intervals: ResolvedInterval[] = ext?.intervals ?? [];

	const root = html('div', 'ltv');
	root.style.setProperty('--ltv-tracks', String(tracks.length));
	root.style.setProperty('--ltv-height', `${H}px`);
	if (ext) {
		root.classList.add('ltv-ext');
		const w = tracks.map((t) => t.width ?? 1);
		root.style.setProperty('--ltv-cols', w.map((x) => `minmax(0, ${x}fr)`).join(' '));
		root.style.setProperty('--ltv-cols-sm', w.map((x) => `minmax(${(3.25 * x).toFixed(3)}rem, ${x}fr)`).join(' '));
		root.style.setProperty('--ltv-min-sm', `calc(2.75rem + ${(3.25 * w.reduce((a, b) => a + b, 0)).toFixed(3)}rem + 2px)`);
	}

	// ---- header row ---------------------------------------------------------
	const depthHead = html('div', 'ltv-head ltv-head-depth');
	depthHead.title = `${L.depth} ${data.depth.type} (${depthUnit}), ${L.reference} ${data.depth.reference}`;
	depthHead.append(
		html('span', 'ltv-sr', L.depth),
		html('span', 'ltv-head-title', data.depth.type),
		html('span', 'ltv-head-unit', depthUnit),
		html('span', 'ltv-head-ref', `${L.reference} ${data.depth.reference}`),
	);
	root.append(depthHead);

	function curveHead(style: CurveStyle): HTMLElement {
		const curve = curveByName.get(style.mnemonic.toUpperCase());
		const unit = unitLabel(curve?.unit, L.noUnit);
		const row = html('div', 'ltv-curve-head');
		row.style.setProperty('--ltv-color', colorOf(style));
		if (style.dashed) row.classList.add('is-dashed');
		// mnemonic may truncate (full name in the tooltip); the unit wraps but is never cut
		const name = html('span', 'ltv-curve-name', style.mnemonic);
		name.title = curve?.description ? `${style.mnemonic}: ${curve.description}` : style.mnemonic;
		const unitEl = html('span', 'ltv-curve-unit', unit);
		if (!curve?.unit?.trim()) unitEl.classList.add('is-missing');
		const scale = html('span', 'ltv-curve-scale', style.scale === 'log' ? L.log : L.linear);
		const line = html('span', 'ltv-curve-line');
		const left = html('span', 'ltv-curve-left', scaleLabel(style.left));
		const right = html('span', 'ltv-curve-right', scaleLabel(style.right));
		row.append(name, scale, unitEl, left, line, right);
		return row;
	}

	for (const track of tracks) {
		const head = html('div', 'ltv-head');
		const kind = track.kind ?? 'curves';
		if (ext) head.classList.add(`is-${kind}`);
		if (track.title) {
			const title = html('div', 'ltv-track-title', track.title);
			title.title = track.title;
			head.append(title);
		}
		if (kind === 'categorical' || kind === 'mismatch') {
			const src = html('div', 'ltv-track-sub', (track.source ?? []).join(kind === 'mismatch' ? ' ≠ ' : ''));
			const desc = track.source?.length === 1 ? curveByName.get(track.source[0].toUpperCase())?.description : undefined;
			src.title = desc ? `${track.source?.[0]}: ${desc}` : src.textContent ?? '';
			head.append(src);
		}
		if (kind === 'band' && track.band) {
			const b = html('div', 'ltv-band-head');
			const sw = html('span', 'ltv-swatch is-shade');
			sw.style.setProperty('--ltv-color', 'var(--ltv-band)');
			sw.setAttribute('aria-hidden', 'true');
			b.append(sw, html('span', undefined, `${track.band.low}–${track.band.high}`));
			b.title = L.band;
			head.append(b);
		}
		for (const style of track.curves) head.append(curveHead(style));
		for (const r of track.refLines ?? []) {
			const row = html('div', 'ltv-ref-head');
			const sw = html('span', 'ltv-swatch is-ref');
			sw.setAttribute('aria-hidden', 'true');
			row.append(sw, html('span', undefined, `${scaleLabel(r.value)}${r.label ? ` ${r.label}` : ''}`));
			head.append(row);
		}
		root.append(head);
	}

	// ---- depth axis (SVG, pixel geometry so the numbers never stretch) -------
	const depthTicks = niceTicks(dMin, dMax, Math.max(4, Math.round(H / 70)));
	const axis = svg('svg', { class: 'ltv-axis', width: '100%', height: H, 'aria-hidden': 'true' });
	for (const t of depthTicks) {
		const y = yOf(t);
		axis.append(svg('line', { x1: '80%', x2: '100%', y1: y, y2: y, class: 'ltv-tick' }));
		const label = svg('text', { x: '74%', y: Math.min(Math.max(y + 4, 10), H - 2), class: 'ltv-tick-label', 'text-anchor': 'end' });
		label.textContent = String(t);
		axis.append(label);
	}
	const axisCell = html('div', 'ltv-plot ltv-plot-depth');
	axisCell.append(axis);
	root.append(axisCell);

	// ---- tracks (canvas) -------------------------------------------------------
	const canvases: Array<{ canvas: HTMLCanvasElement; track: ResolvedTrack; labels: HTMLElement[] }> = [];
	for (const track of tracks) {
		const cell = html('div', 'ltv-plot');
		const canvas = html('canvas', 'ltv-canvas');
		canvas.setAttribute('aria-hidden', 'true');
		cell.append(canvas);
		const labels: HTMLElement[] = [];
		if (track.kind === 'intervals') {
			cell.classList.add('ltv-plot-intervals');
			for (const iv of intervals) {
				if (!iv.label) continue;
				const lab = html('div', 'ltv-interval-label', iv.label);
				lab.style.setProperty('--ltv-color', severityColor(iv.severity));
				if (iv.detail) lab.title = iv.detail;
				lab.dataset.sev = iv.severity;
				lab.dataset.top = String(iv.top);
				lab.dataset.base = String(iv.base);
				labels.push(lab);
				cell.append(lab);
			}
		}
		root.append(cell);
		canvases.push({ canvas, track, labels });
	}

	function draw() {
		const dpr = window.devicePixelRatio || 1;
		// resolve CSS tokens (var(), color-mix) to colours the canvas understands
		const probe = html('span');
		probe.style.cssText = 'position:absolute;visibility:hidden;pointer-events:none';
		root.append(probe);
		const cache = new Map<string, string>();
		const resolve = (css: string) => {
			const hit = cache.get(css);
			if (hit) return hit;
			probe.style.color = '';
			probe.style.color = css;
			const c = getComputedStyle(probe).color;
			cache.set(css, c);
			return c;
		};
		const gridColor = resolve('var(--ltv-grid)');
		for (const { canvas, track, labels } of canvases) {
			const w = canvas.parentElement?.clientWidth ?? 0;
			if (w <= 0) continue;
			canvas.width = Math.round(w * dpr);
			canvas.height = Math.round(H * dpr);
			canvas.style.height = `${H}px`;
			const ctx = canvas.getContext('2d');
			if (!ctx) continue;
			ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
			ctx.clearRect(0, 0, w, H);
			// 1 device pixel wide, snapped to the pixel grid
			const hair = 1 / dpr;
			const snap = (v: number) => (Math.round(v * dpr) + 0.5) / dpr;
			const kind = track.kind ?? 'curves';

			// shaded intervals go under everything else
			for (const iv of intervals) {
				if (kind === 'intervals') break; // brackets only: an envelope fill would hide the labels
				const spans = intervalSpansForTrack(iv, track);
				if (!spans.length) continue;
				const color = resolve(severityColor(iv.severity));
				ctx.fillStyle = color;
				ctx.globalAlpha = 0.28;
				for (const [a, b] of spans) {
					const y0 = yOf(a);
					ctx.fillRect(0, y0, w, Math.max(yOf(b) - y0, 2 * hair));
				}
				ctx.globalAlpha = 1;
			}

			if (kind === 'categorical' || kind === 'mismatch') {
				const src = track.source ?? [];
				const vals = kind === 'mismatch' ? mismatchValues(valuesOf(src[0]), valuesOf(src[1]), nullValue) : valuesOf(src[0]);
				const colors = new Map((track.classes ?? []).map((c) => [c.value, resolve(c.color)]));
				const other = resolve('var(--ltv-other)');
				const mism = resolve('var(--ltv-mismatch)');
				for (const b of categoricalBlocks(depths, vals, nullValue)) {
					if (kind === 'mismatch' && b.value !== 1) continue;
					ctx.fillStyle = kind === 'mismatch' ? mism : (colors.get(b.value) ?? other);
					const y0 = yOf(b.top);
					// at least one device pixel, so a one-sample bed is still seen
					ctx.fillRect(0, y0, w, Math.max(yOf(b.base) - y0, hair));
				}
				ctx.lineWidth = hair;
				ctx.strokeStyle = gridColor;
				ctx.beginPath();
				for (const t of depthTicks) {
					const y = snap(yOf(t));
					ctx.moveTo(0, y);
					ctx.lineTo(3, y);
					ctx.moveTo(w - 3, y);
					ctx.lineTo(w, y);
				}
				ctx.stroke();
				continue;
			}

			if (kind === 'intervals') {
				drawIntervalTrack(ctx, w, labels, hair, resolve);
				continue;
			}

			ctx.lineWidth = hair;
			ctx.strokeStyle = gridColor;
			ctx.beginPath();
			for (const t of depthTicks) {
				const y = snap(yOf(t));
				ctx.moveTo(0, y);
				ctx.lineTo(w, y);
			}
			const first = track.band?.style ?? track.curves[0];
			if (first) {
				const xOf = makeScale(first);
				const ticks = first.scale === 'log' ? logTicks(first.left, first.right) : niceTicks(first.left, first.right, 4);
				for (const t of ticks) {
					const x = xOf(t);
					if (x === null || x <= 0.001 || x >= 0.999) continue;
					ctx.moveTo(snap(x * w), 0);
					ctx.lineTo(snap(x * w), H);
				}
			}
			ctx.stroke();

			if (track.band) drawBandFill(ctx, w, track.band, resolve);

			for (const style of track.curves) {
				const curve = curveByName.get(style.mnemonic.toUpperCase());
				if (!curve) continue;
				const xOf = makeScale(style, nullValue);
				ctx.strokeStyle = resolve(colorOf(style));
				ctx.fillStyle = ctx.strokeStyle;
				ctx.lineWidth = hair;
				ctx.setLineDash(style.dashed ? [4, 3] : []);
				ctx.lineJoin = 'round';
				ctx.beginPath();
				for (const run of drawableRuns(depths, curve.values, xOf)) {
					if (run.length === 1) {
						const i = run[0];
						ctx.fillRect((xOf(curve.values[i]) as number) * w - hair, yOf(depths[i]) - hair, 2 * hair, 2 * hair);
						continue;
					}
					run.forEach((i, k) => {
						const x = (xOf(curve.values[i]) as number) * w;
						const y = yOf(depths[i]);
						if (k === 0) ctx.moveTo(x, y);
						else ctx.lineTo(x, y);
					});
				}
				ctx.stroke();
			}
			ctx.setLineDash([]);

			if (track.band?.measured) drawOutOfBand(ctx, w, track.band, resolve);

			for (const r of track.refLines ?? []) {
				const scaleStyle = track.band?.style ?? track.curves[0];
				if (!scaleStyle) continue;
				const x = makeScale(scaleStyle)(r.value);
				if (x === null || x < 0 || x > 1) continue;
				ctx.strokeStyle = resolve('var(--ltv-ref)');
				ctx.lineWidth = Math.max(hair, 1.5);
				ctx.setLineDash([6, 4]);
				ctx.beginPath();
				const xs = Math.min(Math.max(x * w, 1), w - 1);
				ctx.moveTo(xs, 0);
				ctx.lineTo(xs, H);
				ctx.stroke();
				ctx.setLineDash([]);
			}
		}
		probe.remove();
	}

	function drawBandFill(ctx: CanvasRenderingContext2D, w: number, band: NonNullable<ResolvedTrack['band']>, resolve: (c: string) => string) {
		const xOf = makeScale(band.style, nullValue);
		const lo = valuesOf(band.low);
		const hi = valuesOf(band.high);
		// a run needs both edges; nulls in either end the run (no fill across gaps)
		const both = lo.map((v, i) => (xOf(v) === null || xOf(hi[i]) === null ? null : 1));
		const clamp = (x: number) => Math.min(Math.max(x, 0), 1) * w;
		ctx.fillStyle = resolve('var(--ltv-band)');
		ctx.globalAlpha = 0.45;
		for (const run of drawableRuns(depths, both, (v) => (v === null || v === undefined ? null : 0))) {
			ctx.beginPath();
			run.forEach((i, k) => {
				const x = clamp(xOf(lo[i]) as number);
				const y = yOf(depths[i]);
				if (k === 0) ctx.moveTo(x, y);
				else ctx.lineTo(x, y);
			});
			for (let k = run.length - 1; k >= 0; k--) {
				const i = run[k];
				ctx.lineTo(clamp(xOf(hi[i]) as number), yOf(depths[i]));
			}
			ctx.closePath();
			ctx.fill();
		}
		ctx.globalAlpha = 1;
	}

	function drawOutOfBand(ctx: CanvasRenderingContext2D, w: number, band: NonNullable<ResolvedTrack['band']>, resolve: (c: string) => string) {
		const xOf = makeScale(band.style, nullValue);
		const m = valuesOf(band.measured as string);
		const lo = valuesOf(band.low);
		const hi = valuesOf(band.high);
		ctx.fillStyle = resolve('var(--ltv-oob)');
		const r = 1.6;
		for (let i = 0; i < m.length; i++) {
			const p = bandPosition(m[i], lo[i], hi[i], nullValue);
			if (p === null || p === 0) continue;
			const x = xOf(m[i]);
			if (x === null) continue;
			const cx = Math.min(Math.max(x, 0), 1) * w;
			ctx.beginPath();
			ctx.arc(cx, yOf(depths[i]), r, 0, 2 * Math.PI);
			ctx.fill();
		}
	}

	/**
	 * Interval track: one bracket per interval at the left (overlapping ones side by side), labels
	 * stacked without overlap to the right, and a leader from each bracket's top to its label.
	 */
	function drawIntervalTrack(ctx: CanvasRenderingContext2D, w: number, labels: HTMLElement[], hair: number, resolve: (c: string) => string) {
		const items = labels.map((el) => ({ el, top: Number(el.dataset.top), base: Number(el.dataset.base) }));
		const lanes = assignLanes(items);
		const bar = 3;
		const pitch = bar + 2;
		const labelX = Math.min(2 + (Math.max(-1, ...lanes) + 1) * pitch + 6, w / 3);
		for (const it of items) it.el.style.left = `${labelX}px`;
		const heights = items.map((it) => it.el.offsetHeight);
		const tops = layoutLabels(
			items.map((it) => yOf(it.top)),
			heights,
			H,
		);
		items.forEach((it, k) => {
			it.el.style.top = `${tops[k]}px`;
			const color = resolve(severityColor((it.el.dataset.sev as IntervalSeverity) ?? 'warning'));
			const x0 = 2 + lanes[k] * pitch;
			const y0 = yOf(it.top);
			const y1 = Math.max(yOf(it.base), y0 + 2);
			ctx.fillStyle = color;
			ctx.fillRect(x0, y0, bar, y1 - y0);
			// leader from the bracket's top to the label's first line
			ctx.strokeStyle = color;
			ctx.lineWidth = Math.max(hair, 1);
			ctx.beginPath();
			ctx.moveTo(x0 + bar, Math.min(Math.max(y0, 0), H));
			ctx.lineTo(labelX, tops[k] + Math.min(7, heights[k] / 2));
			ctx.stroke();
		});
	}

	// ---- cursor + readout -------------------------------------------------------
	const cursor = html('div', 'ltv-cursorline');
	cursor.hidden = true;
	const readout = html('div', 'ltv-readout');
	readout.hidden = true;
	const live = html('div', 'ltv-sr');
	live.setAttribute('aria-live', 'polite');
	root.append(cursor, readout, live);

	root.tabIndex = 0;
	root.setAttribute('role', 'group');
	root.setAttribute('aria-label', `${data.well.name}. ${L.ariaLabel}`);

	let current = -1;

	type Row = [string, string, string, boolean | string];

	function describe(i: number): { depth: string; rows: Row[] } {
		const depth = `${formatValue(depths[i])} ${depthUnit} ${data.depth.type} (${data.depth.reference})`;
		const rows: Row[] = [];
		const curveRow = (style: CurveStyle, flag?: string) => {
			const curve = curveByName.get(style.mnemonic.toUpperCase());
			if (!curve) return;
			const v = curve.values[i];
			if (isNull(v, nullValue)) {
				rows.push([style.mnemonic, L.noValue, colorOf(style), false]);
			} else {
				const x = makeScale(style)(v);
				const off = x === null || x < 0 || x > 1;
				rows.push([style.mnemonic, `${formatValue(v as number)} ${unitLabel(curve.unit, L.noUnit)}`, colorOf(style), flag ?? off]);
			}
		};
		for (const track of tracks) {
			const kind = track.kind ?? 'curves';
			if (kind === 'categorical' && track.source) {
				const v = valuesOf(track.source[0])[i];
				const c = track.classes?.find((k) => k.value === v);
				const name = isNull(v, nullValue) ? L.noValue : c ? c.name : `${L.noClass} ${v}`;
				rows.push([track.title ?? track.source[0], name, c?.color ?? 'var(--ltv-other)', false]);
			} else if (kind === 'mismatch' && track.source) {
				const m = mismatchValues([valuesOf(track.source[0])[i]], [valuesOf(track.source[1])[i]], nullValue)[0];
				rows.push([track.title ?? track.source.join(' ≠ '), m === null ? L.noValue : m ? L.differs : L.match, m ? 'var(--ltv-mismatch)' : 'var(--ltv-ink)', false]);
			} else if (kind === 'band' && track.band) {
				const b = track.band;
				const lo = valuesOf(b.low)[i];
				const hi = valuesOf(b.high)[i];
				const unit = unitLabel(curveByName.get(b.low.toUpperCase())?.unit, L.noUnit);
				for (const style of track.curves) {
					const out = style.mnemonic === b.measured ? bandPosition(valuesOf(b.measured)[i], lo, hi, nullValue) : 0;
					curveRow(style, out ? L.outOfBand : undefined);
				}
				const range = isNull(lo, nullValue) || isNull(hi, nullValue) ? L.noValue : `${formatValue(lo as number)}–${formatValue(hi as number)} ${unit}`;
				rows.push([`${b.low}–${b.high}`, range, 'var(--ltv-band)', false]);
			} else if (kind === 'curves') {
				for (const style of track.curves) curveRow(style);
			}
		}
		const d = depths[i];
		for (const iv of intervals) {
			if (d < iv.top || d > iv.base) continue;
			rows.push(['', iv.detail || iv.label, severityColor(iv.severity), false]);
		}
		return { depth, rows };
	}

	function show(i: number, announce: boolean) {
		current = i;
		if (i < 0) {
			readout.hidden = true;
			cursor.hidden = true;
			return;
		}
		const headH = depthHead.offsetHeight;
		const y = yOf(depths[i]);
		cursor.hidden = false;
		cursor.style.top = `${headH + y}px`;
		const { depth, rows } = describe(i);
		readout.replaceChildren();
		readout.append(html('div', 'ltv-readout-depth', depth));
		for (const [name, value, color, off] of rows) {
			const r = html('div', 'ltv-readout-row');
			r.style.setProperty('--ltv-color', color);
			if (name) r.append(html('span', 'ltv-readout-name', name));
			else r.classList.add('is-interval');
			r.append(html('span', 'ltv-readout-value', value));
			if (off) r.append(html('span', 'ltv-readout-off', typeof off === 'string' ? off : L.outOfRange));
			readout.append(r);
		}
		readout.hidden = false;
		readout.style.top = `${Math.min(Math.max(headH + y + 12, headH), headH + H - readout.offsetHeight)}px`;
		if (announce) live.textContent = `${depth}. ${rows.map(([n, v, , off]) => `${n} ${v}${typeof off === 'string' ? ` (${off})` : ''}`.trim()).join(', ')}`;
	}

	function onMove(e: PointerEvent) {
		const plot = (e.target as Element).closest('.ltv-plot');
		if (!plot) return;
		const rect = plot.getBoundingClientRect();
		const y = e.clientY - rect.top;
		if (y < 0 || y > H) return show(-1, false);
		show(nearestIndex(depths, dOf(y)), false);
	}
	function onLeave() {
		if (document.activeElement !== root) show(-1, false);
	}
	function onKey(e: KeyboardEvent) {
		const step = e.shiftKey ? 10 : 1;
		let i = current < 0 ? 0 : current;
		if (e.key === 'ArrowDown') i = Math.min(depths.length - 1, i + step);
		else if (e.key === 'ArrowUp') i = Math.max(0, i - step);
		else if (e.key === 'PageDown') i = Math.min(depths.length - 1, i + 50);
		else if (e.key === 'PageUp') i = Math.max(0, i - 50);
		else if (e.key === 'Home') i = 0;
		else if (e.key === 'End') i = depths.length - 1;
		else if (e.key === 'Escape') return show(-1, false);
		else return;
		e.preventDefault();
		show(i, true);
	}
	function onBlur() {
		show(-1, false);
	}
	root.addEventListener('pointermove', onMove);
	root.addEventListener('pointerdown', onMove);
	root.addEventListener('pointerleave', onLeave);
	root.addEventListener('keydown', onKey);
	root.addEventListener('blur', onBlur);

	container.replaceChildren(root);

	// redraw on resize, on devicePixelRatio change (zoom, moving screens) and on light/dark switch
	let frame = 0;
	const redraw = () => {
		cancelAnimationFrame(frame);
		frame = requestAnimationFrame(draw);
	};
	const ro = new ResizeObserver(redraw);
	ro.observe(root);
	const themeObserver = new MutationObserver(redraw);
	themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'class'] });
	const schemeQuery = window.matchMedia('(prefers-color-scheme: dark)');
	schemeQuery.addEventListener('change', redraw);
	let dprQuery: MediaQueryList | null = null;
	const watchDpr = () => {
		dprQuery?.removeEventListener('change', onDpr);
		dprQuery = window.matchMedia(`(resolution: ${window.devicePixelRatio}dppx)`);
		dprQuery.addEventListener('change', onDpr);
	};
	function onDpr() {
		watchDpr();
		redraw();
	}
	watchDpr();
	draw();

	return {
		setCursor(depth) {
			show(depth === null ? -1 : nearestIndex(depths, depth), false);
		},
		destroy() {
			cancelAnimationFrame(frame);
			ro.disconnect();
			themeObserver.disconnect();
			schemeQuery.removeEventListener('change', redraw);
			dprQuery?.removeEventListener('change', onDpr);
			root.removeEventListener('pointermove', onMove);
			root.removeEventListener('pointerdown', onMove);
			root.removeEventListener('pointerleave', onLeave);
			root.removeEventListener('keydown', onKey);
			root.removeEventListener('blur', onBlur);
			root.remove();
		},
	};
}
