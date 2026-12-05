// DOM layer of the log track viewer: SVG tracks, depth axis, hover / keyboard readout.
import {
	type CurveData,
	type CurveStyle,
	type LogsJson,
	type TrackSpec,
	curvePath,
	defaultTracks,
	formatValue,
	isNull,
	logTicks,
	makeScale,
	nearestIndex,
	niceTicks,
} from './core.ts';

export interface ViewerLabels {
	depth: string;
	reference: string;
	noValue: string;
	linear: string;
	log: string;
	ariaLabel: string;
	outOfRange: string;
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
	linear: 'linear',
	log: 'log',
	ariaLabel: 'Well logs by depth. Use the arrow keys to move the depth cursor.',
	outOfRange: 'off scale',
};

const SVG = 'http://www.w3.org/2000/svg';
const W = 1000; // track viewBox width; tracks stretch horizontally, strokes do not scale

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

function colorOf(style: CurveStyle): string {
	const c = style.color ?? '2';
	return /^[1-4]$/.test(c) ? `var(--ltv-c${c})` : c;
}

export function createLogTrackViewer(container: HTMLElement, data: LogsJson, options: ViewerOptions = {}): ViewerHandle {
	const L = { ...DEFAULT_LABELS, ...options.labels };
	const H = options.height ?? 640;
	const tracks = options.tracks ?? defaultTracks(data);
	const nullValue = data.null_value;
	const depths = data.depth.values;
	const finiteDepths = depths.filter((d) => Number.isFinite(d));
	const dMin = Math.min(...finiteDepths);
	const dMax = Math.max(...finiteDepths);
	const yOf = (d: number) => ((d - dMin) / (dMax - dMin || 1)) * H;
	const dOf = (y: number) => dMin + (y / H) * (dMax - dMin);
	const depthUnit = data.depth.unit;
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
			const row = html('div', 'ltv-curve-head');
			row.style.setProperty('--ltv-color', colorOf(style));
			if (style.dashed) row.classList.add('is-dashed');
			const name = html('span', 'ltv-curve-name', style.mnemonic);
			const unit = html('span', 'ltv-curve-unit', curve?.unit ?? '');
			const scale = html('span', 'ltv-curve-scale', style.scale === 'log' ? L.log : L.linear);
			const line = html('span', 'ltv-curve-line');
			const left = html('span', 'ltv-curve-left', String(Number(style.left.toPrecision(4))));
			const right = html('span', 'ltv-curve-right', String(Number(style.right.toPrecision(4))));
			if (curve?.description) row.title = curve.description;
			row.append(name, unit, scale, left, line, right);
			head.append(row);
		}
		root.append(head);
	}

	// ---- depth axis ---------------------------------------------------------
	const depthTicks = niceTicks(dMin, dMax, Math.max(4, Math.round(H / 70)));
	// No viewBox: the axis keeps pixel geometry so its numbers are never stretched.
	const axis = svg('svg', { class: 'ltv-axis', width: '100%', height: H, 'aria-hidden': 'true' });
	for (const t of depthTicks) {
		const y = yOf(t);
		axis.append(svg('line', { x1: '80%', x2: '100%', y1: y, y2: y, class: 'ltv-tick' }));
		const label = svg('text', { x: '74%', y: Math.min(Math.max(y + 4, 10), H - 2), class: 'ltv-tick-label', 'text-anchor': 'end' });
		label.textContent = String(t);
		axis.append(label);
	}
	const axisCursor = svg('line', { x1: 0, x2: '100%', y1: -10, y2: -10, class: 'ltv-cursor' });
	axis.append(axisCursor);
	const axisCell = html('div', 'ltv-plot ltv-plot-depth');
	axisCell.append(axis);
	root.append(axisCell);

	// ---- tracks ---------------------------------------------------------------
	const cursors: SVGLineElement[] = [axisCursor];
	for (const track of tracks) {
		const plot = svg('svg', {
			class: 'ltv-track',
			viewBox: `0 0 ${W} ${H}`,
			preserveAspectRatio: 'none',
			height: H,
			'aria-hidden': 'true',
		});
		// grid: depth lines + scale lines of the first curve
		const grid = svg('g', { class: 'ltv-grid' });
		for (const t of depthTicks) grid.append(svg('line', { x1: 0, x2: W, y1: yOf(t), y2: yOf(t) }));
		const first = track.curves[0];
		if (first) {
			const xOf = makeScale(first);
			const ticks =
				first.scale === 'log' ? logTicks(first.left, first.right) : niceTicks(first.left, first.right, 4);
			for (const t of ticks) {
				const x = xOf(t);
				if (x === null || x <= 0.001 || x >= 0.999) continue;
				grid.append(svg('line', { x1: x * W, x2: x * W, y1: 0, y2: H }));
			}
		}
		plot.append(grid);
		for (const style of track.curves) {
			const curve = curveByName.get(style.mnemonic.toUpperCase());
			if (!curve) continue;
			const d = curvePath(depths, curve.values, makeScale(style, nullValue), yOf, W);
			const path = svg('path', { d, class: 'ltv-curve' });
			path.style.stroke = colorOf(style);
			if (style.dashed) path.classList.add('is-dashed');
			plot.append(path);
		}
		const cursor = svg('line', { x1: 0, x2: W, y1: -10, y2: -10, class: 'ltv-cursor' });
		plot.append(cursor);
		cursors.push(cursor);
		const cell = html('div', 'ltv-plot');
		cell.append(plot);
		root.append(cell);
	}

	// ---- readout --------------------------------------------------------------
	const readout = html('div', 'ltv-readout');
	readout.hidden = true;
	const live = html('div', 'ltv-sr');
	live.setAttribute('aria-live', 'polite');
	root.append(readout, live);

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
					rows.push([style.mnemonic, `${formatValue(v as number)} ${curve.unit}`, colorOf(style), off]);
				}
			}
		}
		return { depth, rows };
	}

	function show(i: number, announce: boolean) {
		current = i;
		if (i < 0) {
			readout.hidden = true;
			for (const c of cursors) c.setAttribute('y1', '-10'), c.setAttribute('y2', '-10');
			return;
		}
		const y = yOf(depths[i]);
		for (const c of cursors) c.setAttribute('y1', String(y)), c.setAttribute('y2', String(y));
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
		const headH = depthHead.offsetHeight;
		const top = headH + y;
		readout.style.top = `${Math.min(Math.max(top + 12, headH), headH + H - readout.offsetHeight)}px`;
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

	return {
		setCursor(depth) {
			show(depth === null ? -1 : nearestIndex(depths, depth), false);
		},
		destroy() {
			root.removeEventListener('pointermove', onMove);
			root.removeEventListener('pointerdown', onMove);
			root.removeEventListener('pointerleave', onLeave);
			root.removeEventListener('keydown', onKey);
			root.removeEventListener('blur', onBlur);
			root.remove();
		},
	};
}
