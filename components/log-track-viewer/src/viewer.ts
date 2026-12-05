// DOM layer of the log track viewer: canvas tracks (crisp 1 px lines at devicePixelRatio),
// SVG depth axis, hover / keyboard readout.
import {
	type CurveData,
	type CurveStyle,
	type LogsJson,
	type TrackSpec,
	defaultTracks,
	depthsIncreasing,
	drawableRuns,
	formatValue,
	isNull,
	logTicks,
	makeScale,
	nearestIndex,
	niceTicks,
	unitLabel,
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
}

export interface ViewerOptions {
	tracks?: TrackSpec[];
	/** Plot height in CSS pixels. */
	height?: number;
	labels?: Partial<ViewerLabels>;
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
};

const SVG = 'http://www.w3.org/2000/svg';
const FAMILIES = new Set(['gr', 'res', 'neu', 'den', 'son', 'other']);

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

const scaleLabel = (v: number) => String(Number(v.toPrecision(4)));

export function createLogTrackViewer(container: HTMLElement, data: LogsJson, options: ViewerOptions = {}): ViewerHandle {
	const L = { ...DEFAULT_LABELS, ...options.labels };
	const H = options.height ?? 640;
	if (!depthsIncreasing(data.depth.values)) {
		const msg = html('p', 'ltv-error', L.depthNotIncreasing);
		msg.setAttribute('role', 'alert');
		container.replaceChildren(msg);
		return { setCursor() {}, destroy() {} };
	}
	const tracks = options.tracks ?? defaultTracks(data);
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

	const root = html('div', 'ltv');
	root.style.setProperty('--ltv-tracks', String(tracks.length));
	root.style.setProperty('--ltv-height', `${H}px`);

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

	for (const track of tracks) {
		const head = html('div', 'ltv-head');
		for (const style of track.curves) {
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
	const canvases: Array<{ canvas: HTMLCanvasElement; track: TrackSpec }> = [];
	for (const track of tracks) {
		const cell = html('div', 'ltv-plot');
		const canvas = html('canvas', 'ltv-canvas');
		canvas.setAttribute('aria-hidden', 'true');
		cell.append(canvas);
		root.append(cell);
		canvases.push({ canvas, track });
	}

	function draw() {
		const dpr = window.devicePixelRatio || 1;
		// resolve CSS tokens (var(), color-mix) to colours the canvas understands
		const probe = html('span');
		probe.style.cssText = 'position:absolute;visibility:hidden;pointer-events:none';
		root.append(probe);
		const resolve = (css: string) => {
			probe.style.color = '';
			probe.style.color = css;
			return getComputedStyle(probe).color;
		};
		const gridColor = resolve('var(--ltv-grid)');
		for (const { canvas, track } of canvases) {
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
			ctx.lineWidth = hair;
			ctx.strokeStyle = gridColor;
			ctx.beginPath();
			for (const t of depthTicks) {
				const y = snap(yOf(t));
				ctx.moveTo(0, y);
				ctx.lineTo(w, y);
			}
			const first = track.curves[0];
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
		}
		probe.remove();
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

	function describe(i: number): { depth: string; rows: Array<[string, string, string, boolean]> } {
		const depth = `${formatValue(depths[i])} ${depthUnit} ${data.depth.type} (${data.depth.reference})`;
		const rows: Array<[string, string, string, boolean]> = [];
		for (const track of tracks) {
			for (const style of track.curves) {
				const curve = curveByName.get(style.mnemonic.toUpperCase());
				if (!curve) continue;
				const v = curve.values[i];
				if (isNull(v, nullValue)) {
					rows.push([style.mnemonic, L.noValue, colorOf(style), false]);
				} else {
					const x = makeScale(style)(v);
					const off = x === null || x < 0 || x > 1;
					rows.push([style.mnemonic, `${formatValue(v as number)} ${unitLabel(curve.unit, L.noUnit)}`, colorOf(style), off]);
				}
			}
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
			r.append(html('span', 'ltv-readout-name', name), html('span', 'ltv-readout-value', value));
			if (off) r.append(html('span', 'ltv-readout-off', L.outOfRange));
			readout.append(r);
		}
		readout.hidden = false;
		readout.style.top = `${Math.min(Math.max(headH + y + 12, headH), headH + H - readout.offsetHeight)}px`;
		if (announce) live.textContent = `${depth}. ${rows.map(([n, v]) => `${n} ${v}`).join(', ')}`;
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
