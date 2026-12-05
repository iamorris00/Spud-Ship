// "How a model learns from logs: a tree splitting on GR". Vanilla TS + SVG, no dependencies.
import { el, fill, liveRegion, nextId, num, pct, rng, svg, button, type Lang } from '../../shared/util.ts';
import { accuracy, bestCut, forestAccuracy, GRID, growForest, leaves, purity, shaleVotes, size, split, validateTreeData, type Box, type Row, type TreeData } from './core.ts';

export * from './core.ts';

export interface GrTreeLabels {
	cutoff: string;
	best: string;
	axis: string;
	shale: string;
	sand: string;
	stripAria: string;
	question: string;
	yes: string;
	no: string;
	leftLeaf: string;
	rightLeaf: string;
	counts: string;
	purity: string;
	purityHint: string;
	sorted: string;
	treePick: string;
	rows: string;
	newWell: string;
	newWellCallout: string;
	forestTitle: string;
	trees: string;
	forestCuts: string;
	voteAria: string;
	voteAt: string;
	forestScore: string;
	forestNote: string;
	live: string;
	invalid: string;
}

export interface GrTreeOptions {
	lang: Lang;
	labels: GrTreeLabels;
	/** Start cut-off in API (default 80, deliberately not the best). */
	start?: number;
	maxTrees?: number;
}

export interface GrTreeHandle {
	setCut(cut: number): void;
	setNewWell(on: boolean): void;
	setTrees(n: number): void;
	destroy(): void;
}

const W = 420;
const M = { l: 14, r: 14 };
const STRIP_H = 132;
const LANE = { shale: [12, 50], sand: [62, 100] } as const;
const AXIS_Y = 110;

export function createGrTree(root: HTMLElement, data: unknown, opts: GrTreeOptions): GrTreeHandle {
	const L = opts.labels;
	const lang = opts.lang;
	if (!validateTreeData(data)) {
		root.textContent = L.invalid;
		return { setCut() {}, setNewWell() {}, setTrees() {}, destroy() {} };
	}
	const d: TreeData = data;
	const maxTrees = opts.maxTrees ?? 100;
	const forest = growForest(d.train, maxTrees);
	const treeCut = bestCut(d.train);
	let cut = opts.start ?? 80;
	let newWell = false;
	let nTrees = 25;
	const p1 = (v: number) => num(v, lang, 1);

	const x = (gr: number) => M.l + (Math.min(Math.max(gr, GRID.min), GRID.max) / GRID.max) * (W - M.l - M.r);
	const grAt = (px: number) => ((px - M.l) / (W - M.l - M.r)) * GRID.max;
	const snap = (v: number) => Math.min(GRID.max, Math.max(GRID.min, Math.round(v / GRID.step) * GRID.step));

	root.classList.add('aix', 'aix-tree');
	root.textContent = '';

	const rowsNote = el('p', 'aix-note', fill(L.rows, { n: num(d.train.length, lang), wells: d.train_wells.join(', ') }));
	const legend = el('p', 'aix-tree-legend');
	legend.append(el('span', 'aix-tree-key aix-tree-key-shale', L.shale), el('span', 'aix-tree-key aix-tree-key-sand', L.sand));

	// strip plot
	const s = svg('svg', { viewBox: `0 0 ${W} ${STRIP_H}`, class: 'aix-tree-svg', role: 'img', 'aria-label': L.stripAria });
	const shadeL = svg('rect', { y: 4, height: AXIS_Y - 6, class: 'aix-tree-shade-sand' });
	const shadeR = svg('rect', { y: 4, height: AXIS_Y - 6, class: 'aix-tree-shade-shale' });
	const dots = svg('g');
	const axis = svg('g', { class: 'aix-tree-axis' });
	axis.append(svg('line', { x1: x(0), x2: x(GRID.max), y1: AXIS_Y, y2: AXIS_Y }));
	for (let v = 0; v <= GRID.max; v += 25) {
		axis.append(svg('line', { x1: x(v), x2: x(v), y1: AXIS_Y, y2: AXIS_Y + 4 }));
		const tx = svg('text', { x: x(v), y: AXIS_Y + 15, 'text-anchor': 'middle' });
		tx.textContent = String(v);
		axis.append(tx);
	}
	const cutLine = svg('line', { y1: 2, y2: AXIS_Y, class: 'aix-tree-cut' });
	const cutHandle = svg('rect', { y: 0, width: 10, height: 10, class: 'aix-tree-handle' });
	s.append(shadeL, shadeR, dots, axis, cutLine, cutHandle);

	const jitterOf = (rows: Row[], seed: number) => {
		const r = rng(seed);
		return rows.map((row) => {
			const [a, b] = LANE[row.lith];
			return a + 4 + r() * (b - a - 8);
		});
	};
	const jTrain = jitterOf(d.train, 3);
	const jNew = jitterOf(d.new, 5);

	function drawDots(): void {
		dots.textContent = '';
		const rows = newWell ? d.new : d.train;
		const js = newWell ? jNew : jTrain;
		rows.forEach((r, i) => {
			const c = svg('circle', { cx: x(r.gr).toFixed(1), cy: js[i].toFixed(1), r: 3.1, class: `aix-tree-dot aix-tree-${r.lith}` });
			dots.append(c);
		});
	}

	// controls
	const controls = el('div', 'aix-tree-controls');
	const sliderId = nextId('aix-tree-cut');
	const sliderLabel = el('label', 'aix-tree-slider-label');
	sliderLabel.htmlFor = sliderId;
	const sliderText = el('span', undefined, L.cutoff);
	const sliderVal = el('output', 'aix-mono aix-tree-val');
	sliderLabel.append(sliderText, ' ', sliderVal);
	const slider = el('input', 'aix-range');
	slider.type = 'range';
	slider.id = sliderId;
	slider.min = String(GRID.min);
	slider.max = String(GRID.max);
	slider.step = String(GRID.step);
	const row = el('div', 'aix-row');
	const bestBtn = button('aix-btn', L.best);
	const newId = nextId('aix-tree-new');
	const newLabel = el('label', 'aix-check');
	newLabel.htmlFor = newId;
	const newBox = el('input');
	newBox.type = 'checkbox';
	newBox.id = newId;
	newLabel.append(newBox, el('span', undefined, fill(L.newWell, { well: d.new_well })));
	row.append(bestBtn, newLabel);
	controls.append(sliderLabel, slider, row);

	// tree diagram
	const diagram = el('div', 'aix-tree-diagram');
	const rootNode = el('p', 'aix-tree-root aix-mono');
	const branches = el('div', 'aix-tree-branches');
	const mkLeaf = (side: 'left' | 'right') => {
		const leaf = el('div', `aix-tree-leaf aix-tree-leaf-${side}`);
		const edge = el('span', 'aix-tree-edge aix-mono', side === 'left' ? L.yes : L.no);
		const title = el('strong', undefined, side === 'left' ? L.leftLeaf : L.rightLeaf);
		const counts = el('span', 'aix-tree-counts');
		const bar = el('div', 'aix-tree-bar');
		bar.setAttribute('aria-hidden', 'true');
		const bSand = el('span', 'aix-tree-bar-sand');
		const bShale = el('span', 'aix-tree-bar-shale');
		bar.append(bSand, bShale);
		const pur = el('span', 'aix-tree-purity aix-mono');
		pur.title = L.purityHint;
		leaf.append(edge, title, counts, bar, pur);
		branches.append(leaf);
		return { counts, bSand, bShale, pur };
	};
	const leftLeaf = mkLeaf('left');
	const rightLeaf = mkLeaf('right');
	diagram.append(rootNode, branches);

	const score = el('div', 'aix-tree-score');
	const scoreName = el('span', undefined, L.sorted);
	const scoreTrack = el('div', 'aix-tree-track');
	const scoreFill = el('div', 'aix-tree-fill');
	scoreTrack.append(scoreFill);
	const scoreVal = el('span', 'aix-mono aix-tree-score-val');
	score.append(scoreName, scoreTrack, scoreVal);
	const pick = el('p', 'aix-note', fill(L.treePick, { cut: p1(treeCut) }));
	const purityNote = el('p', 'aix-note', L.purityHint);
	const callout = el('p', 'aix-callout aix-tree-callout');
	callout.hidden = true;

	// forest
	const forestSec = el('section', 'aix-tree-forest');
	const forestTitle = el('p', 'aix-label', L.forestTitle);
	const treesId = nextId('aix-tree-n');
	const treesLabel = el('label', 'aix-tree-slider-label');
	treesLabel.htmlFor = treesId;
	const treesVal = el('output', 'aix-mono aix-tree-val');
	treesLabel.append(el('span', undefined, L.trees), ' ', treesVal);
	const treesSlider = el('input', 'aix-range');
	treesSlider.type = 'range';
	treesSlider.id = treesId;
	treesSlider.min = '1';
	treesSlider.max = String(maxTrees);
	treesSlider.step = '1';
	const FH = 66;
	const fsvg = svg('svg', { viewBox: `0 0 ${W} ${FH}`, class: 'aix-tree-svg aix-tree-fsvg', role: 'img', 'aria-label': L.voteAria });
	const ticks = svg('g', { class: 'aix-tree-ticks' });
	const band = svg('g');
	const CELL = 2.5;
	const cells: SVGRectElement[] = [];
	for (let v = 0; v < GRID.max; v += CELL) {
		const r = svg('rect', { x: x(v).toFixed(2), y: 24, width: (x(v + CELL) - x(v) + 0.3).toFixed(2), height: 18, class: 'aix-tree-cell' });
		cells.push(r);
		band.append(r);
	}
	const fCut = svg('line', { y1: 2, y2: 46, class: 'aix-tree-cut' });
	const faxis = svg('g', { class: 'aix-tree-axis' });
	for (let v = 0; v <= GRID.max; v += 25) {
		const tx = svg('text', { x: x(v), y: 60, 'text-anchor': 'middle' });
		tx.textContent = String(v);
		faxis.append(tx);
	}
	fsvg.append(ticks, band, fCut, faxis);
	const forestCuts = el('p', 'aix-note', L.forestCuts);
	const voteAt = el('p', 'aix-tree-vote');
	const forestScore = el('p', 'aix-mono aix-tree-fscore');
	const forestNote = el('p', 'aix-note', L.forestNote);
	forestSec.append(forestTitle, treesLabel, treesSlider, fsvg, forestCuts, voteAt, forestScore, forestNote);

	const live = liveRegion();
	root.append(rowsNote, legend, s, controls, diagram, score, pick, purityNote, callout, forestSec, live);

	const setBox = (leaf: ReturnType<typeof mkLeaf>, b: Box) => {
		const n = size(b);
		leaf.counts.textContent = fill(L.counts, { sand: num(b.sand, lang), shale: num(b.shale, lang) });
		leaf.bSand.style.width = n ? `${(b.sand / n) * 100}%` : '0';
		leaf.bShale.style.width = n ? `${(b.shale / n) * 100}%` : '0';
		const p = purity(b);
		leaf.pur.textContent = fill(L.purity, { p: p === null ? '–' : pct(p, lang) });
	};

	function render(announce = false): void {
		const trainSplit = split(d.train, cut);
		const lv = leaves(trainSplit);
		const rows = newWell ? d.new : d.train;
		const sp = newWell ? split(d.new, cut) : trainSplit;
		const acc = accuracy(rows, cut, lv);

		slider.value = String(cut);
		sliderVal.textContent = `${p1(cut)} API`;
		const cx = x(cut);
		shadeL.setAttribute('x', String(x(0)));
		shadeL.setAttribute('width', String(Math.max(0, cx - x(0))));
		shadeR.setAttribute('x', String(cx));
		shadeR.setAttribute('width', String(Math.max(0, x(GRID.max) - cx)));
		cutLine.setAttribute('x1', String(cx));
		cutLine.setAttribute('x2', String(cx));
		cutHandle.setAttribute('x', String(cx - 5));
		fCut.setAttribute('x1', String(cx));
		fCut.setAttribute('x2', String(cx));

		rootNode.textContent = fill(L.question, { cut: p1(cut) });
		setBox(leftLeaf, sp.left);
		setBox(rightLeaf, sp.right);
		scoreFill.style.transform = `scaleX(${acc.toFixed(4)})`;
		scoreVal.textContent = pct(acc, lang);
		callout.hidden = !newWell;
		callout.textContent = fill(L.newWellCallout, { acc: pct(accuracy(d.new, cut, lv), lang) });
		root.classList.toggle('aix-tree-newwell', newWell);

		// forest
		const trees = forest.slice(0, nTrees);
		treesSlider.value = String(nTrees);
		treesVal.textContent = String(nTrees);
		ticks.textContent = '';
		for (const t of trees) ticks.append(svg('line', { x1: x(t.cut), x2: x(t.cut), y1: 4, y2: 18, class: 'aix-tree-tick' }));
		cells.forEach((c, i) => {
			const share = shaleVotes(trees, i * CELL + CELL / 2) / trees.length;
			c.style.fillOpacity = share.toFixed(3);
		});
		voteAt.textContent = fill(L.voteAt, { gr: p1(cut), k: shaleVotes(trees, cut), n: trees.length });
		forestScore.textContent = fill(L.forestScore, { train: pct(forestAccuracy(trees, d.train), lang), newWell: pct(forestAccuracy(trees, d.new), lang) });

		if (announce) live.textContent = fill(L.live, { cut: p1(cut), acc: pct(acc, lang) });
	}

	const setCut = (v: number) => {
		cut = snap(v);
		render(true);
	};
	slider.addEventListener('input', () => setCut(Number(slider.value)));
	bestBtn.addEventListener('click', () => setCut(treeCut));
	newBox.addEventListener('change', () => {
		newWell = newBox.checked;
		drawDots();
		render(true);
	});
	treesSlider.addEventListener('input', () => {
		nTrees = Number(treesSlider.value);
		render();
	});
	// drag the cut-off line on the plot
	let dragging = false;
	const fromPointer = (e: PointerEvent) => {
		const box = s.getBoundingClientRect();
		setCut(grAt(((e.clientX - box.left) / box.width) * W));
	};
	s.addEventListener('pointerdown', (e) => {
		dragging = true;
		s.setPointerCapture(e.pointerId);
		fromPointer(e);
	});
	s.addEventListener('pointermove', (e) => dragging && fromPointer(e));
	s.addEventListener('pointerup', () => (dragging = false));
	s.addEventListener('pointercancel', () => (dragging = false));

	drawDots();
	render();

	return {
		setCut,
		setNewWell(on) {
			newWell = on;
			newBox.checked = on;
			drawDots();
			render();
		},
		setTrees(n) {
			nTrees = Math.max(1, Math.min(maxTrees, Math.round(n)));
			render();
		},
		destroy() {
			root.textContent = '';
		},
	};
}
