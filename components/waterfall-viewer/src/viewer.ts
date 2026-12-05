// DOM layer of the waterfall / image viewer: canvas image at device resolution, colour bar,
// SVG axes, hover / keyboard readout, and profile slices (under and right of the image) on click.
import {
	type AxisMap,
	type WaterfallJson,
	axisMap,
	axisTitle,
	colSlice,
	colorAt,
	fill,
	formatValue,
	isColormap,
	isGap,
	nearestIndex,
	niceTicks,
	pixelCells,
	renderPixels,
	rowSlice,
	runs,
	validateWaterfall,
	zRange,
} from './core.ts';

export interface WaterfallLabels {
	synthetic: string;
	gap: string;
	noUnit: string;
	/** {title}, {x}, {y}, {z} */
	ariaLabel: string;
	hint: string;
	/** {z}, {axis}, {value} */
	profileAt: string;
	clear: string;
	/** {codes} */
	invalid: string;
	colorbar: string;
}

export interface WaterfallOptions {
	/** Image height in CSS pixels. */
	height?: number;
	labels?: Partial<WaterfallLabels>;
	/** Slice to show on load, in axis values (nearest cell is used). */
	initial?: { x?: number; y?: number };
	/** Display text that replaces the file's title and axis labels (e.g. a translation). Units are never replaced. */
	text?: Partial<{ title: string; x: string; y: string; z: string }>;
}

export interface WaterfallHandle {
	/** Select the slice nearest to (x, y) in axis values; null clears it. */
	select(x: number | null, y?: number | null): void;
	destroy(): void;
}

const DEFAULT_LABELS: WaterfallLabels = {
	synthetic: 'Synthetic',
	gap: 'gap (no data)',
	noUnit: 'no unit',
	ariaLabel: '{title}. Image of {z} by {x} and {y}. Arrow keys move the cursor (Shift: 10 cells), Enter shows the profiles, Escape clears.',
	hint: 'Click the image, or focus it and press Enter, to draw the profiles.',
	profileAt: '{z} at {axis} = {value}',
	clear: 'Clear profiles',
	invalid: 'This data cannot be shown ({codes}).',
	colorbar: 'Colour scale',
};

const SVG = 'http://www.w3.org/2000/svg';
const PROFILE_H = 88;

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

const pct = (f: number) => `${(f * 100).toFixed(3)}%`;

export function createWaterfallViewer(container: HTMLElement, source: WaterfallJson, options: WaterfallOptions = {}): WaterfallHandle {
	const L = { ...DEFAULT_LABELS, ...options.labels };
	const tx = options.text ?? {};
	const data: WaterfallJson = source?.x && source?.y && source?.z
		? {
				...source,
				title: tx.title ?? source.title,
				x: { ...source.x, label: tx.x ?? source.x.label },
				y: { ...source.y, label: tx.y ?? source.y.label },
				z: { ...source.z, label: tx.z ?? source.z.label },
			}
		: source;
	const H = options.height ?? 420;
	const errors = validateWaterfall(data);
	if (errors.length) {
		const msg = html('p', 'wfv-error', fill(L.invalid, { codes: errors.join(', ') }));
		msg.setAttribute('role', 'alert');
		container.replaceChildren(msg);
		return { select() {}, destroy() {} };
	}

	const cmap = isColormap(data.colormap) ? data.colormap : 'thermal';
	const xs = data.x.values;
	const ys = data.y.values;
	const rows = data.z.values;
	const range = zRange(rows, cmap) as [number, number];
	const xMap: AxisMap = axisMap(xs, false);
	const yMap: AxisMap = axisMap(ys, data.y.direction === 'up');
	const unit = (u: string) => (u?.trim() ? u.trim() : L.noUnit);
	const xTitle = axisTitle(data.x, L.noUnit);
	const yTitle = axisTitle(data.y, L.noUnit);
	const zTitle = axisTitle(data.z, L.noUnit);
	const fmtX = (j: number) => `${formatValue(xs[j])} ${unit(data.x.unit)}`;
	const fmtY = (i: number) => `${formatValue(ys[i])} ${unit(data.y.unit)}`;
	const fmtZ = (v: number | null | undefined) => (isGap(v) ? L.gap : `${formatValue(v as number)} ${unit(data.z.unit)}`);
	// +1 when a higher index sits further right / further down on screen
	const xStep = xMap.frac(xs[xs.length - 1]) >= xMap.frac(xs[0]) ? 1 : -1;
	const yStep = yMap.frac(ys[ys.length - 1]) >= yMap.frac(ys[0]) ? 1 : -1;

	const root = html('div', 'wfv');
	root.style.setProperty('--wfv-height', `${H}px`);
	root.style.setProperty('--wfv-profile', `${PROFILE_H}px`);

	// ---- title + provenance badge ------------------------------------------------
	const head = html('div', 'wfv-head');
	head.append(html('span', 'wfv-title', data.title));
	if (data.provenance?.synthetic) head.append(html('span', 'wfv-badge', L.synthetic));
	root.append(head);

	// ---- colour bar (CSS gradient from the same colour map) -----------------------
	const scale = html('div', 'wfv-scale');
	scale.setAttribute('role', 'img');
	scale.setAttribute('aria-label', `${L.colorbar}: ${zTitle}, ${formatValue(range[0])} – ${formatValue(range[1])}`);
	const stops = Array.from({ length: 11 }, (_, k) => `rgb(${colorAt(cmap, k / 10).join(' ')}) ${k * 10}%`);
	const bar = html('div', 'wfv-scale-bar');
	bar.style.background = `linear-gradient(to right, ${stops.join(', ')})`;
	const ticks = html('div', 'wfv-scale-ticks');
	ticks.setAttribute('aria-hidden', 'true');
	for (const t of niceTicks(range[0], range[1], 5)) {
		const f = (t - range[0]) / (range[1] - range[0]);
		if (f < -1e-9 || f > 1 + 1e-9) continue;
		const tick = html('span', 'wfv-scale-tick', String(t));
		tick.style.left = pct(f);
		ticks.append(tick);
	}
	const gapKey = html('span', 'wfv-gap-key');
	gapKey.append(html('span', 'wfv-gap-swatch'), html('span', '', L.gap));
	const scaleHead = html('div', 'wfv-scale-head');
	scaleHead.append(html('span', 'wfv-scale-title', zTitle), gapKey);
	scale.append(scaleHead, bar, ticks);
	root.append(scale);

	// ---- plot grid ----------------------------------------------------------------
	const grid = html('div', 'wfv-grid');
	const yTitleEl = html('div', 'wfv-ytitle', `${yTitle} ${data.y.direction === 'down' ? '↓' : '↑'}`);
	const vTitleEl = html('div', 'wfv-vtitle', unit(data.z.unit));

	const yAxis = svg('svg', { class: 'wfv-axis', width: '100%', height: H, 'aria-hidden': 'true' });
	for (const t of niceTicks(yMap.lo, yMap.hi, Math.max(4, Math.round(H / 60)))) {
		const f = yMap.frac(t);
		if (f < 0 || f > 1) continue;
		yAxis.append(svg('line', { x1: '82%', x2: '100%', y1: pct(f), y2: pct(f), class: 'wfv-tick' }));
		const label = svg('text', { x: '76%', y: pct(f), dy: '0.32em', 'text-anchor': 'end', class: 'wfv-tick-label' });
		label.textContent = String(t);
		yAxis.append(label);
	}
	const yAxisCell = html('div', 'wfv-yaxis');
	yAxisCell.append(yAxis);

	const image = html('div', 'wfv-image');
	const canvas = html('canvas', 'wfv-canvas');
	canvas.setAttribute('aria-hidden', 'true');
	const hoverH = html('div', 'wfv-line wfv-hline is-hover');
	const hoverV = html('div', 'wfv-line wfv-vline is-hover');
	const selH = html('div', 'wfv-line wfv-hline is-sel');
	const selV = html('div', 'wfv-line wfv-vline is-sel');
	const readout = html('div', 'wfv-readout');
	for (const el of [hoverH, hoverV, selH, selV, readout]) el.hidden = true;
	image.append(canvas, selH, selV, hoverH, hoverV, readout);
	image.tabIndex = 0;
	image.setAttribute('role', 'group');
	image.setAttribute('aria-label', fill(L.ariaLabel, { title: data.title, x: xTitle, y: yTitle, z: zTitle }));

	const vProf = html('div', 'wfv-vprof');
	const vCanvas = html('canvas', 'wfv-canvas');
	vCanvas.setAttribute('aria-hidden', 'true');
	vProf.append(vCanvas);

	const xAxis = svg('svg', { class: 'wfv-axis', width: '100%', height: 22, 'aria-hidden': 'true' });
	for (const t of niceTicks(xMap.lo, xMap.hi, 6)) {
		const f = xMap.frac(t);
		if (f < 0 || f > 1) continue;
		xAxis.append(svg('line', { x1: pct(f), x2: pct(f), y1: 0, y2: 5, class: 'wfv-tick' }));
		const label = svg('text', { x: pct(f), y: 17, 'text-anchor': 'middle', class: 'wfv-tick-label' });
		label.textContent = String(t);
		xAxis.append(label);
	}
	const xAxisCell = html('div', 'wfv-xaxis');
	xAxisCell.append(xAxis);
	const zTicksV = html('div', 'wfv-zticks-v');
	zTicksV.setAttribute('aria-hidden', 'true');
	const vLo = html('span');
	const vHi = html('span');
	zTicksV.append(vLo, vHi);
	const xTitleEl = html('div', 'wfv-xtitle', xTitle);

	const zTicksH = html('div', 'wfv-zticks-h');
	zTicksH.setAttribute('aria-hidden', 'true');
	const hHi = html('span');
	const hLo = html('span');
	zTicksH.append(hHi, hLo);
	const hProf = html('div', 'wfv-hprof');
	const hCanvas = html('canvas', 'wfv-canvas');
	hCanvas.setAttribute('aria-hidden', 'true');
	hProf.append(hCanvas);

	grid.append(yTitleEl, vTitleEl, yAxisCell, image, vProf, html('div'), xAxisCell, zTicksV, html('div'), xTitleEl, html('div'), zTicksH, hProf, html('div'));
	root.append(grid);

	// ---- captions -----------------------------------------------------------------
	const foot = html('div', 'wfv-foot');
	const capV = html('p', 'wfv-cap wfv-cap-v');
	const capH = html('p', 'wfv-cap wfv-cap-h');
	const hint = html('p', 'wfv-hint', L.hint);
	const clear = html('button', 'wfv-clear', L.clear);
	clear.type = 'button';
	clear.hidden = true;
	foot.append(capV, capH, hint, clear);
	const live = html('div', 'wfv-sr');
	live.setAttribute('aria-live', 'polite');
	root.append(foot, live);

	// ---- state ----------------------------------------------------------------------
	let hover: [number, number] | null = null; // [i (y), j (x)]
	let sel: [number, number] | null = null;

	const yFrac = (i: number) => yMap.frac(ys[i]);
	const xFrac = (j: number) => xMap.frac(xs[j]);

	function placeLines(hl: HTMLElement, vl: HTMLElement, cell: [number, number] | null) {
		hl.hidden = vl.hidden = !cell;
		if (!cell) return;
		hl.style.top = pct(yFrac(cell[0]));
		vl.style.left = pct(xFrac(cell[1]));
	}

	function describe([i, j]: [number, number]) {
		return [
			[data.x.label, fmtX(j)],
			[data.y.label, fmtY(i)],
			[data.z.label, fmtZ(rows[i][j])],
		] as const;
	}

	function showHover(cell: [number, number] | null, announce: boolean) {
		hover = cell;
		placeLines(hoverH, hoverV, cell);
		readout.hidden = !cell;
		drawProfiles();
		if (!cell) return;
		readout.replaceChildren();
		describe(cell).forEach(([k, v], n) => {
			const row = html('div', n === 2 ? 'wfv-readout-row is-z' : 'wfv-readout-row');
			if (n === 2 && isGap(rows[cell[0]][cell[1]])) row.classList.add('is-gap');
			row.append(html('span', 'wfv-readout-key', k), html('span', 'wfv-readout-val', v));
			readout.append(row);
		});
		// keep the readout inside the image: flip to the other side of the cursor near the edges
		const fx = xFrac(cell[1]);
		const fy = yFrac(cell[0]);
		readout.style.left = fx > 0.55 ? '' : `calc(${pct(fx)} + 10px)`;
		readout.style.right = fx > 0.55 ? `calc(${pct(1 - fx)} + 10px)` : '';
		readout.style.top = fy > 0.6 ? '' : `calc(${pct(fy)} + 10px)`;
		readout.style.bottom = fy > 0.6 ? `calc(${pct(1 - fy)} + 10px)` : '';
		if (announce) live.textContent = describe(cell).map(([k, v]) => `${k} ${v}`).join(', ');
	}

	function select(cell: [number, number] | null, announce: boolean) {
		sel = cell;
		placeLines(selH, selV, cell);
		clear.hidden = !cell;
		hint.hidden = !!cell;
		capV.textContent = cell ? fill(L.profileAt, { z: data.z.label, axis: data.x.label, value: fmtX(cell[1]) }) : '';
		capH.textContent = cell ? fill(L.profileAt, { z: data.z.label, axis: data.y.label, value: fmtY(cell[0]) }) : '';
		capV.hidden = capH.hidden = !cell;
		drawProfiles();
		if (announce) live.textContent = cell ? `${capV.textContent}. ${capH.textContent}.` : '';
	}

	// ---- drawing -----------------------------------------------------------------------
	let colors = { line: '#000', grid: '#ccc', accent: '#b8460b', muted: '#777' };

	function resolveColors() {
		const probe = html('span');
		probe.style.cssText = 'position:absolute;visibility:hidden;pointer-events:none';
		root.append(probe);
		const resolve = (css: string) => {
			probe.style.color = '';
			probe.style.color = css;
			return getComputedStyle(probe).color;
		};
		colors = { line: resolve('var(--wfv-ink)'), grid: resolve('var(--wfv-grid)'), accent: resolve('var(--wfv-accent)'), muted: resolve('var(--wfv-muted)') };
		probe.remove();
	}

	function sizeCanvas(c: HTMLCanvasElement, w: number, h: number) {
		const dpr = window.devicePixelRatio || 1;
		c.width = Math.max(1, Math.round(w * dpr));
		c.height = Math.max(1, Math.round(h * dpr));
		c.style.height = `${h}px`;
		const ctx = c.getContext('2d');
		ctx?.setTransform(dpr, 0, 0, dpr, 0, 0);
		ctx?.clearRect(0, 0, w, h);
		return ctx;
	}

	function drawImage() {
		const w = image.clientWidth;
		if (w <= 0) return;
		const dpr = window.devicePixelRatio || 1;
		canvas.width = Math.max(1, Math.round(w * dpr));
		canvas.height = Math.max(1, Math.round(H * dpr));
		canvas.style.height = `${H}px`;
		const ctx = canvas.getContext('2d');
		if (!ctx) return;
		const px = renderPixels(rows, pixelCells(xMap.edges, canvas.width), pixelCells(yMap.edges, canvas.height), cmap, range);
		ctx.putImageData(new ImageData(px, canvas.width, canvas.height), 0, 0);
	}

	/** One stroke per run of real values: a profile never bridges a gap. */
	function strokeRuns(ctx: CanvasRenderingContext2D, values: Array<number | null>, at: (k: number, v: number) => [number, number]) {
		ctx.beginPath();
		for (const run of runs(values)) {
			if (run.length === 1) {
				const [x, y] = at(run[0], values[run[0]] as number);
				ctx.rect(x - 1, y - 1, 2, 2);
				continue;
			}
			run.forEach((k, n) => {
				const [x, y] = at(k, values[k] as number);
				if (n === 0) ctx.moveTo(x, y);
				else ctx.lineTo(x, y);
			});
		}
		ctx.stroke();
	}

	/** Each profile is scaled to its own slice (min..max of real values), so its shape is readable. */
	function sliceScale(values: Array<number | null>, lo: HTMLElement, hi: HTMLElement) {
		const r = zRange([values], 'thermal');
		lo.textContent = r ? formatValue(r[0]) : '';
		hi.textContent = r ? formatValue(r[1]) : '';
		return (v: number) => (r ? (v - r[0]) / (r[1] - r[0] || 1) : 0.5);
	}

	function drawProfiles() {
		const pad = 4;
		const vValues = sel ? colSlice(rows, sel[1]) : [];
		const hValues = sel ? rowSlice(rows, sel[0]) : [];
		const vf = sliceScale(vValues, vLo, vHi);
		const hf = sliceScale(hValues, hLo, hHi);
		// vertical profile: z along y at the selected column
		const vw = vProf.clientWidth;
		const vctx = vw > 0 ? sizeCanvas(vCanvas, vw, H) : null;
		if (vctx) {
			vctx.lineWidth = 1;
			vctx.strokeStyle = colors.grid;
			vctx.strokeRect(0.5, 0.5, vw - 1, H - 1);
			if (hover) {
				vctx.strokeStyle = colors.muted;
				vctx.beginPath();
				vctx.moveTo(0, yFrac(hover[0]) * H);
				vctx.lineTo(vw, yFrac(hover[0]) * H);
				vctx.stroke();
			}
			if (sel) {
				vctx.strokeStyle = colors.line;
				vctx.lineWidth = 1.25;
				vctx.lineJoin = 'round';
				strokeRuns(vctx, vValues, (i, v) => [pad + vf(v) * (vw - 2 * pad), yFrac(i) * H]);
			}
		}
		// horizontal profile: z along x at the selected row
		const hw = hProf.clientWidth;
		const hctx = hw > 0 ? sizeCanvas(hCanvas, hw, PROFILE_H) : null;
		if (hctx) {
			hctx.lineWidth = 1;
			hctx.strokeStyle = colors.grid;
			hctx.strokeRect(0.5, 0.5, hw - 1, PROFILE_H - 1);
			if (hover) {
				hctx.strokeStyle = colors.muted;
				hctx.beginPath();
				hctx.moveTo(xFrac(hover[1]) * hw, 0);
				hctx.lineTo(xFrac(hover[1]) * hw, PROFILE_H);
				hctx.stroke();
			}
			if (sel) {
				hctx.strokeStyle = colors.line;
				hctx.lineWidth = 1.25;
				hctx.lineJoin = 'round';
				strokeRuns(hctx, hValues, (j, v) => [xFrac(j) * hw, PROFILE_H - pad - hf(v) * (PROFILE_H - 2 * pad)]);
			}
		}
	}

	function draw() {
		resolveColors();
		drawImage();
		drawProfiles();
	}

	// ---- interaction ---------------------------------------------------------------------
	function cellAt(e: PointerEvent | MouseEvent): [number, number] | null {
		const rect = image.getBoundingClientRect();
		const fx = (e.clientX - rect.left) / rect.width;
		const fy = (e.clientY - rect.top) / rect.height;
		if (fx < 0 || fx > 1 || fy < 0 || fy > 1) return null;
		return [nearestIndex(ys, yMap.value(fy)), nearestIndex(xs, xMap.value(fx))];
	}
	const onMove = (e: PointerEvent) => showHover(cellAt(e), false);
	const onLeave = () => {
		if (document.activeElement !== image) showHover(null, false);
	};
	const onClick = (e: MouseEvent) => {
		const cell = cellAt(e);
		if (cell) select(cell, true);
	};
	const onFocus = () => {
		if (!hover) showHover(sel ?? [Math.floor(ys.length / 2), Math.floor(xs.length / 2)], true);
	};
	const onBlur = () => showHover(null, false);
	const onKey = (e: KeyboardEvent) => {
		const n = e.shiftKey ? 10 : 1;
		let [i, j] = hover ?? sel ?? [Math.floor(ys.length / 2), Math.floor(xs.length / 2)];
		const clampI = (v: number) => Math.min(ys.length - 1, Math.max(0, v));
		const clampJ = (v: number) => Math.min(xs.length - 1, Math.max(0, v));
		switch (e.key) {
			case 'ArrowDown':
				i = clampI(i + n * yStep);
				break;
			case 'ArrowUp':
				i = clampI(i - n * yStep);
				break;
			case 'ArrowRight':
				j = clampJ(j + n * xStep);
				break;
			case 'ArrowLeft':
				j = clampJ(j - n * xStep);
				break;
			case 'Home':
				j = xStep > 0 ? 0 : xs.length - 1;
				break;
			case 'End':
				j = xStep > 0 ? xs.length - 1 : 0;
				break;
			case 'PageUp':
				i = yStep > 0 ? 0 : ys.length - 1;
				break;
			case 'PageDown':
				i = yStep > 0 ? ys.length - 1 : 0;
				break;
			case 'Enter':
			case ' ':
				e.preventDefault();
				select([i, j], true);
				return;
			case 'Escape':
				if (sel) select(null, true);
				return;
			default:
				return;
		}
		e.preventDefault();
		showHover([i, j], true);
	};
	const onClear = () => {
		select(null, true);
		image.focus();
	};
	image.addEventListener('pointermove', onMove);
	image.addEventListener('pointerleave', onLeave);
	image.addEventListener('click', onClick);
	image.addEventListener('focus', onFocus);
	image.addEventListener('blur', onBlur);
	image.addEventListener('keydown', onKey);
	clear.addEventListener('click', onClear);

	container.replaceChildren(root);

	const init = options.initial;
	if (init && (init.x !== undefined || init.y !== undefined)) {
		const j = init.x !== undefined ? nearestIndex(xs, init.x) : Math.floor(xs.length / 2);
		const i = init.y !== undefined ? nearestIndex(ys, init.y) : Math.floor(ys.length / 2);
		select([i, j], false);
	} else select(null, false);

	// redraw on resize, devicePixelRatio change (zoom, other screen) and light/dark switch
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
		select(x, y) {
			if (x === null) return select(null, false);
			select([y === null || y === undefined ? Math.floor(ys.length / 2) : nearestIndex(ys, y), nearestIndex(xs, x)], false);
		},
		destroy() {
			cancelAnimationFrame(frame);
			ro.disconnect();
			themeObserver.disconnect();
			schemeQuery.removeEventListener('change', redraw);
			dprQuery?.removeEventListener('change', onDpr);
			image.removeEventListener('pointermove', onMove);
			image.removeEventListener('pointerleave', onLeave);
			image.removeEventListener('click', onClick);
			image.removeEventListener('focus', onFocus);
			image.removeEventListener('blur', onBlur);
			image.removeEventListener('keydown', onKey);
			clear.removeEventListener('click', onClear);
			root.remove();
		},
	};
}
