import { assignRows, initialState, overridesFor, scenarioKey, toggleDepth, toggleMode, validateResults, type SimState, type SplitMode, type SplitResults } from './core.ts';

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
}

export interface SimulatorOptions {
	labels?: Partial<SimulatorLabels>;
	/** Language for `label_overrides` in the results file (default: the page's <html lang>). */
	lang?: string;
	/** Which by-well fold is drawn (default 0). */
	fold?: number;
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
};

const pick = (o: Record<string, string>): Partial<SimulatorLabels> =>
	Object.fromEntries(Object.entries(o).filter(([k]) => k in DEFAULTS)) as Partial<SimulatorLabels>;

const NS = 'http://www.w3.org/2000/svg';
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

	// wells
	const rows = r.wells[0].strip.length;
	const colW = 20;
	const gap = 8;
	const rowH = 7;
	const markW = 4;
	const width = r.wells.length * (colW + markW + gap) - gap;
	const height = rows * rowH + 14;
	const s = svg('svg', { viewBox: `0 0 ${width} ${height}`, class: 'spl-svg', role: 'img', 'aria-label': L.wellsAria, preserveAspectRatio: 'xMidYMin meet' });
	const marks: SVGRectElement[][] = [];
	const liths: SVGRectElement[][] = [];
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
			const mark = svg('rect', { x: x + colW + 1, y: ri * rowH, width: markW, height: rowH - 1, class: 'spl-mark' });
			mark.style.transitionDelay = `${Math.min(ri * 12 + wi * 6, 600)}ms`;
			g.append(lith, mark);
			lr.push(lith);
			mr.push(mark);
		});
		const label = svg('text', { x: x + colW / 2, y: rows * rowH + 11, class: 'spl-wlabel', 'text-anchor': 'middle' });
		label.textContent = String(wi + 1);
		g.append(label);
		s.append(g);
		marks.push(mr);
		liths.push(lr);
	});
	const legend = el('p', 'spl-legend');
	const keyTrain = el('span', 'spl-key spl-key-train', L.train);
	const keyTest = el('span', 'spl-key spl-key-test', L.test);
	legend.append(keyTrain, keyTest);
	const shown = new Set(r.wells.flatMap((w) => w.strip));
	const lithLegend = el('p', 'spl-legend spl-lith-legend');
	for (const c of r.classes.filter((c) => shown.has(c.id))) {
		const chip = el('span', 'spl-chip', c.name);
		chip.style.setProperty('--spl-chip', `var(--spl-c${c.id % 12})`);
		lithLegend.append(chip);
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

	root.append(controls, s, legend, lithLegend, bars, summary, callout, calloutDepth);

	function render(): void {
		const split = assignRows(r, state.mode, fold);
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
