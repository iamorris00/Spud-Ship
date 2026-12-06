import {
	assignRows,
	hasPredictions,
	initialState,
	mismatches,
	overridesFor,
	predictedKeys,
	predictedStrip,
	scenarioKey,
	toggleDepth,
	toggleMode,
	validateResults,
	wellError,
	wellLabel,
	type SimState,
	type SplitMode,
	type SplitResults,
} from './core.ts';

export interface SimulatorLabels {
	random: string;
	byWell: string;
	depth: string;
	train: string;
	test: string;
	accuracy: string;
	macroF1: string;
	baseline: string;
	baselineHint: string;
	calloutRandom: string;
	calloutByWell: string;
	calloutDepth: string;
	summary: string; // {mode} {acc} {f1} {base}
	wellsAria: string;
	invalid: string;
	/** Column heads of the true-vs-predicted layout (used only when the results carry `wells[].predicted`). */
	trueStrip: string;
	predRandom: string;
	predByWell: string;
	/** Legend key for a predicted block whose class differs from the true one. */
	mismatch: string;
	/** Text under the true column, before the match counts under the predicted columns. */
	matchLabel: string;
	/** Read-out per well: {well} {r} {w} {n}. */
	wellAgree: string;
	/** Note under the panels: how the predicted columns were made. */
	predNote: string;
	/** Per-well error chart (used only when the results carry `error_figure`). */
	errorTitle: string;
	/** Key of the acceptance line: {v}. */
	errorLimit: string;
}

export interface SimulatorOptions {
	labels?: Partial<SimulatorLabels>;
	/** Language for `label_overrides` in the results file (default: the page's <html lang>). */
	lang?: string;
	/** Which by-well fold is drawn (default 0). */
	fold?: number;
	/** Display names replacing `classes[].name`, keyed by the file's name (e.g. the Spanish page). Missing keys keep the file's name. */
	classNames?: Record<string, string>;
}

export interface SimulatorHandle {
	getState(): SimState;
	setMode(mode: SplitMode): void;
	setDepth(on: boolean): void;
	destroy(): void;
}

const DEFAULTS: SimulatorLabels = {
	random: 'Random split',
	byWell: 'By-well split',
	depth: 'Add depth as a feature',
	train: 'train',
	test: 'test',
	accuracy: 'Accuracy',
	macroF1: 'Macro-F1',
	baseline: 'Always the majority class',
	baselineHint: 'score of a model that always answers the most common lithology',
	calloutRandom:
		'Random split: rows from the same well land in both train and test. A test sample has a near twin less than a metre away in the training set, so the model is partly remembering the well, not learning the rock.',
	calloutByWell:
		'By-well split: the test wells are never seen in training. This is what you face with a new well, so this is the score to trust.',
	calloutDepth:
		'Depth is a leak. With a random split it lets the model look up the neighbouring rows of the same well. With a by-well split that lookup is impossible.',
	summary: '{mode}: accuracy {acc}, macro-F1 {f1}, majority-class baseline {base}.',
	wellsAria: 'Wells as columns of coloured rows. Each row is a depth block, shallow at the top; the mark on the right shows train or test.',
	invalid: 'The results file does not have the expected shape.',
	trueStrip: 'True',
	predRandom: 'Random',
	predByWell: 'By well',
	mismatch: 'predicted ≠ true',
	matchLabel: 'match',
	wellAgree: '{well}: the random-split prediction matches the true class in {r} of {n} blocks; the by-well prediction in {w} of {n}.',
	predNote:
		'Predicted columns are out-of-fold: random split, each row was predicted by a model trained on the other folds, which include its neighbours; by well, each well was predicted by a model that never saw it.',
	errorTitle: 'Error per well',
	errorLimit: 'acceptance limit {v}',
};

const pick = (o: Record<string, string>): Partial<SimulatorLabels> =>
	Object.fromEntries(Object.entries(o).filter(([k]) => k in DEFAULTS)) as Partial<SimulatorLabels>;

const NS = 'http://www.w3.org/2000/svg';
let uid = 0;
const pct = (v: number) => `${(v * 100).toFixed(1)}%`;

function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string): HTMLElementTagNameMap[K] {
	const e = document.createElement(tag);
	if (cls) e.className = cls;
	if (text !== undefined) e.textContent = text;
	return e;
}
function svg<K extends keyof SVGElementTagNameMap>(tag: K, attrs: Record<string, string | number> = {}): SVGElementTagNameMap[K] {
	const e = document.createElementNS(NS, tag);
	for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, String(v));
	return e;
}

export function createSplitSimulator(root: HTMLElement, data: unknown, opts: SimulatorOptions = {}): SimulatorHandle {
	const L: SimulatorLabels = { ...DEFAULTS, ...opts.labels };
	if (!validateResults(data)) {
		root.textContent = L.invalid;
		return { getState: initialState, setMode() {}, setDepth() {}, destroy() {} };
	}
	const r: SplitResults = data;
	Object.assign(L, pick(overridesFor(r, opts.lang ?? document.documentElement.lang ?? 'en')));
	const fold = opts.fold ?? 0;
	let state = initialState();

	root.classList.add('spl');
	root.textContent = '';

	// controls
	const controls = el('div', 'spl-controls');
	const group = el('div', 'spl-toggle');
	group.setAttribute('role', 'group');
	const btnRandom = el('button', 'spl-btn', L.random);
	const btnWell = el('button', 'spl-btn', L.byWell);
	for (const b of [btnRandom, btnWell]) b.type = 'button';
	group.append(btnRandom, btnWell);
	const depthLabel = el('label', 'spl-depth');
	const depthBox = el('input');
	depthBox.type = 'checkbox';
	depthLabel.append(depthBox, el('span', undefined, L.depth));
	controls.append(group, depthLabel);

	// class colours: a results file may set `classes[].color`; otherwise the CSS palette by id applies
	const colorOf = new Map(r.classes.filter((c) => typeof c.color === 'string').map((c) => [c.id, c.color as string]));
	const paint = (rect: SVGRectElement, c: number) => {
		const col = colorOf.get(c);
		if (col) rect.style.fill = col;
	};

	// wells: legacy layout (one coloured column per well) or, when every well carries predicted strips, one panel per well
	const predictedLayout = hasPredictions(r);
	const marks: SVGRectElement[][] = [];
	const liths: SVGRectElement[][] = [];
	let wellsView: HTMLElement | SVGSVGElement;
	let updatePredicted: (() => void) | undefined;
	if (!predictedLayout) {
		const rows = r.wells[0].strip.length;
		const colW = 20;
		const gap = 8;
		const rowH = 7;
		const markW = 4;
		const width = r.wells.length * (colW + markW + gap) - gap;
		const height = rows * rowH + 14;
		const s = svg('svg', { viewBox: `0 0 ${width} ${height}`, class: 'spl-svg', role: 'img', 'aria-label': L.wellsAria, preserveAspectRatio: 'xMidYMin meet' });
		r.wells.forEach((w, wi) => {
			const x = wi * (colW + markW + gap);
			const g = svg('g');
			const title = svg('title');
			title.textContent = w.name;
			g.append(title);
			const mr: SVGRectElement[] = [];
			const lr: SVGRectElement[] = [];
			w.strip.forEach((c, ri) => {
				const lith = svg('rect', { x, y: ri * rowH, width: colW, height: rowH - 1, class: `spl-lith spl-c${c % 12}` });
				paint(lith, c);
				const mark = svg('rect', { x: x + colW + 1, y: ri * rowH, width: markW, height: rowH - 1, class: 'spl-mark' });
				mark.style.transitionDelay = `${Math.min(ri * 12 + wi * 6, 600)}ms`;
				g.append(lith, mark);
				lr.push(lith);
				mr.push(mark);
			});
			const label = svg('text', { x: x + colW / 2, y: rows * rowH + 11, class: 'spl-wlabel', 'text-anchor': 'middle' });
			label.textContent = wellLabel(r, wi);
			g.append(label);
			s.append(g);
			marks.push(mr);
			liths.push(lr);
		});
		wellsView = s;
	} else {
		// Panel per well: true column (with the train/test mark), then the random-split and by-well predictions.
		// Units: true 16 + 1 + mark 4 + 5 + pred 22 + 3 + pred 22 = 73 wide; rows of 4.
		const TW = 16;
		const MW = 4;
		const PW = 22;
		const rowH = 4;
		const xMark = TW + 1;
		const xR = xMark + MW + 5;
		const xW = xR + PW + 3;
		const width = xW + PW;
		const panels = el('div', 'spl-wells');
		panels.setAttribute('role', 'group');
		panels.setAttribute('aria-label', L.wellsAria);
		uid += 1;
		const hatchId = `spl-hatch-${uid}`;
		const predRects: { r: SVGRectElement[]; w: SVGRectElement[]; missR: SVGRectElement[]; missW: SVGRectElement[] }[] = [];
		const counts: { r: HTMLElement; w: HTMLElement; panel: HTMLElement }[] = [];
		const heads: { r: HTMLElement; w: HTMLElement }[] = [];
		const frames: SVGRectElement[] = [];
		r.wells.forEach((w, wi) => {
			const n = w.strip.length;
			const panel = el('div', 'spl-well');
			panel.setAttribute('role', 'img');
			const name = el('p', 'spl-well-name', w.label ?? w.name);
			name.title = w.name;
			const head = el('div', 'spl-cols spl-colheads');
			const hT = el('span', 'spl-colhead', L.trueStrip);
			const hR = el('span', 'spl-colhead', L.predRandom);
			const hW = el('span', 'spl-colhead', L.predByWell);
			head.append(hT, hR, hW);
			const s = svg('svg', { viewBox: `-1 -1 ${width + 2} ${n * rowH + 2}`, class: 'spl-well-svg', 'aria-hidden': 'true', preserveAspectRatio: 'xMidYMin meet' });
			if (wi === 0) {
				const defs = svg('defs');
				const pat = svg('pattern', { id: hatchId, width: 2.4, height: 2.4, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)' });
				pat.append(svg('rect', { width: 1, height: 2.4, class: 'spl-hatch-line' }));
				defs.append(pat);
				s.append(defs);
			}
			const frame = svg('rect', { x: xR - 0.8, y: -0.8, width: PW + 1.6, height: n * rowH + 0.6, class: 'spl-frame' });
			s.append(frame);
			frames.push(frame);
			const mr: SVGRectElement[] = [];
			const lr: SVGRectElement[] = [];
			const pr = { r: [] as SVGRectElement[], w: [] as SVGRectElement[], missR: [] as SVGRectElement[], missW: [] as SVGRectElement[] };
			w.strip.forEach((c, ri) => {
				const y = ri * rowH;
				const h = rowH - 0.6;
				const lith = svg('rect', { x: 0, y, width: TW, height: h, class: `spl-lith spl-c${c % 12}` });
				paint(lith, c);
				const mark = svg('rect', { x: xMark, y, width: MW, height: h, class: 'spl-mark' });
				mark.style.transitionDelay = `${Math.min(ri * 12 + wi * 6, 600)}ms`;
				const cellR = svg('rect', { x: xR, y, width: PW, height: h, class: 'spl-lith spl-pred' });
				const cellW = svg('rect', { x: xW, y, width: PW, height: h, class: 'spl-lith spl-pred' });
				const missR = svg('rect', { x: xR, y, width: PW, height: h, class: 'spl-miss', fill: `url(#${hatchId})` });
				const missW = svg('rect', { x: xW, y, width: PW, height: h, class: 'spl-miss', fill: `url(#${hatchId})` });
				s.append(lith, mark, cellR, cellW, missR, missW);
				lr.push(lith);
				mr.push(mark);
				pr.r.push(cellR);
				pr.w.push(cellW);
				pr.missR.push(missR);
				pr.missW.push(missW);
			});
			const foot = el('div', 'spl-cols spl-colfoot');
			const cR = el('span', 'spl-count');
			const cW = el('span', 'spl-count');
			foot.append(el('span', 'spl-count-label', L.matchLabel), cR, cW);
			panel.append(name, head, s, foot);
			panels.append(panel);
			marks.push(mr);
			liths.push(lr);
			predRects.push(pr);
			counts.push({ r: cR, w: cW, panel });
			heads.push({ r: hR, w: hW });
		});
		const note = el('p', 'spl-pred-note', L.predNote);
		const wrap = el('div', 'spl-wells-wrap');
		wrap.append(panels, note);
		wellsView = wrap;
		updatePredicted = () => {
			const keys = predictedKeys(state);
			r.wells.forEach((w, wi) => {
				const pR = predictedStrip(w, keys.random) ?? [];
				const pW = predictedStrip(w, keys.byWell) ?? [];
				const mR = mismatches(w.strip, pR);
				const mW = mismatches(w.strip, pW);
				const set = (cells: SVGRectElement[], miss: SVGRectElement[], p: number[], m: boolean[]) =>
					cells.forEach((cell, ri) => {
						const c = p[ri];
						cell.setAttribute('class', `spl-lith spl-pred spl-c${c % 12}`);
						cell.style.fill = colorOf.get(c) ?? '';
						miss[ri].classList.toggle('spl-miss-on', m[ri]);
					});
				set(predRects[wi].r, predRects[wi].missR, pR, mR);
				set(predRects[wi].w, predRects[wi].missW, pW, mW);
				const n = w.strip.length;
				const okR = mR.filter((x) => !x).length;
				const okW = mW.filter((x) => !x).length;
				counts[wi].r.textContent = `${okR}/${n}`;
				counts[wi].w.textContent = `${okW}/${n}`;
				counts[wi].panel.setAttribute(
					'aria-label',
					L.wellAgree.replace('{well}', w.name).replace('{r}', String(okR)).replace('{w}', String(okW)).replaceAll('{n}', String(n)),
				);
				const onR = state.mode === 'random';
				heads[wi].r.classList.toggle('spl-colhead-on', onR);
				heads[wi].w.classList.toggle('spl-colhead-on', !onR);
				frames[wi].setAttribute('x', String((onR ? xR : xW) - 0.8));
			});
		};
	}
	const legend = el('p', 'spl-legend');
	const keyTrain = el('span', 'spl-key spl-key-train', L.train);
	const keyTest = el('span', 'spl-key spl-key-test', L.test);
	legend.append(keyTrain, keyTest);
	if (predictedLayout) legend.append(el('span', 'spl-key spl-key-miss', L.mismatch));
	const shown = new Set(r.wells.flatMap((w) => w.strip));
	const lithLegend = el('p', 'spl-legend spl-lith-legend');
	for (const c of r.classes.filter((c) => shown.has(c.id))) {
		const chip = el('span', 'spl-chip', opts.classNames?.[c.name] ?? c.name);
		chip.style.setProperty('--spl-chip', c.color ?? `var(--spl-c${c.id % 12})`);
		lithLegend.append(chip);
	}

	// per-well error chart (optional)
	const fig = r.error_figure;
	const errWells = fig ? r.wells.filter((w) => wellError(w, 'random') !== undefined || wellError(w, 'by_well') !== undefined) : [];
	let errView: HTMLElement | undefined;
	let updateErrors: (() => void) | undefined;
	if (fig && errWells.length) {
		const unit = fig.unit ?? '';
		const dec = fig.decimals ?? 0;
		const limit = typeof fig.threshold === 'number' ? fig.threshold : undefined;
		const fmt = (v: number) => `${v.toFixed(dec)}${unit}`;
		const box = el('div', 'spl-err');
		box.append(el('p', 'spl-err-title', L.errorTitle));
		const key = el('p', 'spl-legend spl-err-key');
		key.append(el('span', 'spl-ekey spl-ekey-random', L.random), el('span', 'spl-ekey spl-ekey-well', L.byWell));
		if (limit !== undefined) key.append(el('span', 'spl-ekey spl-ekey-limit', L.errorLimit.replace('{v}', fmt(limit))));
		box.append(key);
		type ErrRow = { fill: HTMLElement; val: HTMLElement; mode: SplitMode; w: (typeof errWells)[number]; row: HTMLElement };
		const rowsEl: ErrRow[] = [];
		const lines: HTMLElement[] = [];
		for (const w of errWells) {
			const grp = el('div', 'spl-err-well');
			grp.append(el('span', 'spl-err-name', w.label ?? w.name));
			for (const mode of ['random', 'byWell'] as const) {
				const row = el('div', 'spl-err-row');
				const track = el('div', 'spl-track spl-err-track');
				track.setAttribute('role', 'presentation');
				const fill = el('div', `spl-fill ${mode === 'random' ? 'spl-err-random' : 'spl-err-byw'}`);
				track.append(fill);
				if (limit !== undefined) {
					const line = el('div', 'spl-err-limit');
					track.append(line);
					lines.push(line);
				}
				const val = el('span', 'spl-bar-val');
				row.append(el('span', 'spl-err-mode', mode === 'random' ? L.predRandom : L.predByWell), track, val);
				grp.append(row);
				rowsEl.push({ fill, val, mode, w, row });
			}
			box.append(grp);
		}
		errView = box;
		updateErrors = () => {
			const keys = predictedKeys(state);
			const v = (x: ErrRow) => wellError(x.w, x.mode === 'random' ? keys.random : keys.byWell);
			const max = Math.max(...rowsEl.map((x) => v(x) ?? 0), limit ?? 0) * 1.04 || 1;
			for (const x of rowsEl) {
				const e = v(x);
				x.fill.style.width = e === undefined ? '0' : `${((e / max) * 100).toFixed(2)}%`;
				x.val.textContent = e === undefined ? '–' : fmt(e);
				x.row.classList.toggle('spl-err-on', (x.mode === 'random') === (state.mode === 'random'));
			}
			for (const line of lines) line.style.left = `${(((limit ?? 0) / max) * 100).toFixed(2)}%`;
		};
	}

	// scores
	const bars = el('div', 'spl-bars');
	const barDefs = [
		{ key: 'accuracy' as const, label: L.accuracy, cls: 'spl-acc' },
		{ key: 'macro_f1' as const, label: L.macroF1, cls: 'spl-f1' },
		{ key: 'baseline' as const, label: L.baseline, cls: 'spl-base' },
	];
	const fills: Record<string, HTMLElement> = {};
	const vals: Record<string, HTMLElement> = {};
	for (const d of barDefs) {
		const row = el('div', 'spl-bar');
		const name = el('span', 'spl-bar-name', d.label);
		if (d.key === 'baseline') name.title = L.baselineHint;
		const track = el('div', 'spl-track');
		track.setAttribute('role', 'presentation');
		const fill = el('div', `spl-fill ${d.cls}`);
		track.append(fill);
		const val = el('span', 'spl-bar-val');
		row.append(name, track, val);
		bars.append(row);
		fills[d.key] = fill;
		vals[d.key] = val;
	}
	const summary = el('p', 'spl-summary');
	summary.setAttribute('aria-live', 'polite');
	const callout = el('p', 'spl-callout');
	const calloutDepth = el('p', 'spl-callout spl-callout-depth', L.calloutDepth);

	root.append(controls, wellsView, legend, lithLegend);
	if (errView) root.append(errView);
	root.append(bars, summary, callout, calloutDepth);

	function render(): void {
		// Predicted layout, by well: each well shown was predicted with itself held out, so all its rows are test.
		const split = predictedLayout && state.mode === 'byWell' ? r.wells.map((w) => w.strip.map(() => true)) : assignRows(r, state.mode, fold);
		split.forEach((col, wi) =>
			col.forEach((isTest, ri) => {
				marks[wi][ri].classList.toggle('spl-test', isTest);
				liths[wi][ri].classList.toggle('spl-held', isTest);
			}),
		);
		const sc = r.scenarios[scenarioKey(state)].mean;
		for (const d of barDefs) {
			fills[d.key].style.width = `${(sc[d.key] * 100).toFixed(1)}%`;
			vals[d.key].textContent = pct(sc[d.key]);
		}
		const modeLabel = state.mode === 'random' ? L.random : L.byWell;
		summary.textContent = L.summary.replace('{mode}', modeLabel).replace('{acc}', pct(sc.accuracy)).replace('{f1}', pct(sc.macro_f1)).replace('{base}', pct(sc.baseline));
		callout.textContent = state.mode === 'random' ? L.calloutRandom : L.calloutByWell;
		calloutDepth.hidden = !state.depth;
		btnRandom.setAttribute('aria-pressed', String(state.mode === 'random'));
		btnWell.setAttribute('aria-pressed', String(state.mode === 'byWell'));
		depthBox.checked = state.depth;
		updatePredicted?.();
		updateErrors?.();
	}

	const onRandom = () => setMode('random');
	const onWell = () => setMode('byWell');
	const onDepth = () => {
		state = toggleDepth(state);
		render();
	};
	function setMode(mode: SplitMode): void {
		if (state.mode !== mode) state = toggleMode(state);
		render();
	}
	btnRandom.addEventListener('click', onRandom);
	btnWell.addEventListener('click', onWell);
	depthBox.addEventListener('change', onDepth);
	render();

	return {
		getState: () => state,
		setMode,
		setDepth(on) {
			if (state.depth !== on) state = toggleDepth(state);
			render();
		},
		destroy() {
			btnRandom.removeEventListener('click', onRandom);
			btnWell.removeEventListener('click', onWell);
			depthBox.removeEventListener('change', onDepth);
			root.textContent = '';
		},
	};
}
