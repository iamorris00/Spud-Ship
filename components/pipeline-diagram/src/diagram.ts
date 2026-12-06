// DOM layer of the pipeline diagram: HTML stage buttons over an SVG of arrows, a detail panel,
// Play / Pause, roving-tabindex keyboard navigation.
import {
	defaultIndex,
	type Half,
	type PipelineSpec,
	type PlayEvent,
	type PlayState,
	initialState,
	LOOP,
	loopAngle,
	loopArc,
	loopPoint,
	navigate,
	reduce,
	resolveEdges,
	resolveVerdict,
	tabStop,
	type VerdictStatus,
} from './core.ts';

export interface PipelineLabels {
	play: string;
	pause: string;
	whatHappens: string;
	watch: string;
	example: string;
	/** Shown in the panel before any stage is selected. */
	hint: string;
	/** "{n}" and "{total}" are replaced. */
	stageOf: string;
	/** Accessible name of the stage group. */
	stages: string;
	/** Heading of the verdict footer. */
	verdict: string;
	/** Badge text per verdict status (a verdict's own `badge` wins). */
	verdictPass: string;
	verdictFail: string;
	verdictRefused: string;
}

export interface PipelineOptions {
	labels?: Partial<PipelineLabels>;
	/** Optional drawing title shown in the bar above the diagram. */
	title?: string;
	/** Time on each stage while playing, ms. */
	dwellMs?: number;
}

export interface PipelineHandle {
	select(index: number): void;
	play(): void;
	pause(): void;
	state(): PlayState;
	destroy(): void;
}

const DEFAULT_LABELS: PipelineLabels = {
	play: 'Play',
	pause: 'Pause',
	whatHappens: 'What happens',
	watch: 'What to watch',
	example: 'Example',
	hint: 'Select a stage to see what happens there, or press Play to step through them.',
	stageOf: 'Stage {n} of {total}',
	stages: 'Stages. Use the arrow keys to move between them.',
	verdict: 'Verdict',
	verdictPass: 'Pass',
	verdictFail: 'Fail',
	verdictRefused: 'Refused',
};

const BADGE_LABEL: Record<VerdictStatus, keyof PipelineLabels> = {
	pass: 'verdictPass',
	fail: 'verdictFail',
	refused: 'verdictRefused',
};

const SVG = 'http://www.w3.org/2000/svg';
let instances = 0;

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

const pad2 = (i: number) => String(i).padStart(2, '0');

function playIcon(): SVGSVGElement {
	const s = svg('svg', { viewBox: '0 0 12 12', class: 'pd-icon', 'aria-hidden': 'true' });
	s.append(svg('path', { class: 'pd-icon-play', d: 'M3 1.5L10.5 6L3 10.5Z' }));
	s.append(svg('path', { class: 'pd-icon-pause', d: 'M2.5 1.5H5V10.5H2.5ZM7 1.5H9.5V10.5H7Z' }));
	return s;
}

function linkArrow(): SVGSVGElement {
	const s = svg('svg', { viewBox: '0 0 24 12', class: 'pd-link-svg', 'aria-hidden': 'true' });
	s.append(svg('line', { class: 'pd-edge-line', x1: 1, y1: 6, x2: 18, y2: 6 }));
	s.append(svg('polygon', { class: 'pd-edge-head', points: '23,6 17,2.5 17,9.5' }));
	return s;
}

export function createPipelineDiagram(container: HTMLElement, spec: PipelineSpec, options: PipelineOptions = {}): PipelineHandle {
	const L = { ...DEFAULT_LABELS, ...options.labels };
	const dwell = options.dwellMs ?? 3800;
	const n = spec.stages.length;
	const uid = `pd-${spec.id}-${++instances}`;
	const edges = resolveEdges(spec);
	const stageOf = (i: number) => L.stageOf.replace('{n}', String(i + 1)).replace('{total}', String(n));

	const root = html('div', `pd pd--${spec.layout}`);
	root.style.setProperty('--pd-dwell', `${dwell}ms`);

	// ---- bar: drawing title, stage counter, play/pause ------------------------------------------
	const bar = html('div', 'pd-bar');
	if (options.title) bar.append(html('span', 'pd-figtitle', options.title));
	const counter = html('span', 'pd-counter');
	counter.setAttribute('aria-hidden', 'true');
	const playBtn = html('button', 'pd-play');
	playBtn.type = 'button';
	const playText = html('span', 'pd-play-text', L.play);
	playBtn.append(playIcon(), playText);
	const controls = html('div', 'pd-controls');
	controls.append(counter, playBtn);
	bar.append(controls);

	// ---- stages --------------------------------------------------------------------------------
	const body = html('div', 'pd-body');
	const canvas = html('div', 'pd-canvas');
	canvas.setAttribute('role', 'group');
	canvas.setAttribute('aria-label', L.stages);

	const nodes: HTMLButtonElement[] = spec.stages.map((stage, i) => {
		const b = html('button', 'pd-node');
		b.type = 'button';
		b.id = `${uid}-${stage.id}`;
		b.dataset.index = String(i);
		b.setAttribute('aria-pressed', 'false');
		b.setAttribute('aria-controls', `${uid}-panel`);
		b.setAttribute('aria-label', `${stage.title}. ${stageOf(i)}`);
		b.append(html('span', 'pd-node-num', pad2(i + 1)), html('span', 'pd-node-title', stage.title), html('span', 'pd-node-bar'));
		return b;
	});

	// edges, keyed by the index of the stage they point to
	const edgeEls = new Map<number, Element[]>();
	const addEdgeEl = (to: number, el: Element) => edgeEls.set(to, [...(edgeEls.get(to) ?? []), el]);
	let drawLoop = () => {};

	if (spec.layout === 'loop') {
		const art = svg('svg', { class: 'pd-edges', viewBox: '0 0 100 100', 'aria-hidden': 'true' });
		art.append(svg('circle', { class: 'pd-guide', cx: LOOP.cx, cy: LOOP.cy, r: LOOP.r }));
		art.append(svg('path', { class: 'pd-centre', d: `M${LOOP.cx - 2} ${LOOP.cy}H${LOOP.cx + 2}M${LOOP.cx} ${LOOP.cy - 2}V${LOOP.cy + 2}` }));
		canvas.append(art);
		const arcs = edges.map((e) => {
			const g = svg('g', { class: e.isReturn ? 'pd-edge is-return' : 'pd-edge' });
			const path = svg('path', { class: 'pd-edge-line' });
			const head = svg('polygon', { class: 'pd-edge-head' });
			g.append(path, head);
			art.append(g);
			addEdgeEl(e.toIndex, g);
			let label: HTMLElement | null = null;
			if (e.label) {
				label = html('span', e.isReturn ? 'pd-edge-label is-return' : 'pd-edge-label', e.label);
				label.setAttribute('aria-hidden', 'true');
				canvas.append(label);
				addEdgeEl(e.toIndex, label);
			}
			return { e, path, head, label };
		});
		nodes.forEach((b, i) => {
			const p = loopPoint(loopAngle(i, n));
			b.style.left = `${p.x}%`;
			b.style.top = `${p.y}%`;
			canvas.append(b);
		});
		drawLoop = () => {
			const w = canvas.clientWidth;
			if (w <= 0) return;
			const k = 100 / w;
			const halves: Half[] = nodes.map((b) => ({ w: (b.offsetWidth / 2) * k, h: (b.offsetHeight / 2) * k }));
			for (const { e, path, head, label } of arcs) {
				const arc = loopArc(e.fromIndex, e.toIndex, n, halves);
				path.setAttribute('d', arc.d);
				head.setAttribute('points', arc.head);
				if (label) {
					label.style.left = `${arc.label.x}%`;
					label.style.top = `${arc.label.y}%`;
				}
			}
		};
	} else {
		nodes.forEach((b, i) => {
			if (i > 0) {
				const link = html('div', 'pd-link');
				link.setAttribute('aria-hidden', 'true');
				const e = edges.find((x) => x.toIndex === i);
				if (e) {
					link.append(linkArrow());
					if (e.label) link.append(html('span', 'pd-edge-label', e.label));
					addEdgeEl(i, link);
				} else {
					link.classList.add('is-empty');
				}
				canvas.append(link);
			}
			canvas.append(b);
		});
	}

	// ---- detail panel: every stage stacked in one grid cell, so its height never jumps ------------
	const panel = html('div', 'pd-panel');
	panel.id = `${uid}-panel`;
	const hint = html('p', 'pd-pane pd-hint', L.hint);
	const panes = spec.stages.map((stage, i) => {
		const pane = html('div', 'pd-pane');
		const head = html('p', 'pd-pane-head');
		head.append(html('span', 'pd-pane-num', `${pad2(i + 1)} / ${pad2(n)}`), html('span', 'pd-pane-title', stage.title));
		const dl = html('dl', 'pd-pane-list');
		const row = (cls: string, term: string, content: Node) => {
			const div = html('div', cls);
			const dd = html('dd');
			dd.append(content);
			div.append(html('dt', undefined, term), dd);
			dl.append(div);
		};
		row('pd-row', L.whatHappens, document.createTextNode(stage.body));
		if (stage.watch) row('pd-row pd-row-watch', L.watch, document.createTextNode(stage.watch));
		if (stage.example) {
			const pre = html('pre', 'pd-example');
			pre.append(html('code', undefined, stage.example));
			pre.tabIndex = 0; // may scroll sideways on narrow screens
			row('pd-row', L.example, pre);
		}
		pane.append(head, dl);
		return pane;
	});
	panel.append(hint, ...panes);
	const live = html('div', 'pd-sr');
	live.setAttribute('aria-live', 'polite');

	body.append(canvas, panel);
	root.append(bar, body);

	// ---- verdict footer (optional): heading, badge, one status line ------------------------------
	const verdict = resolveVerdict(spec);
	if (verdict) {
		const foot = html('p', `pd-verdict pd-verdict--${verdict.status}`);
		foot.append(
			html('span', 'pd-verdict-title', verdict.title ?? L.verdict),
			html('span', 'pd-verdict-badge', verdict.badge ?? L[BADGE_LABEL[verdict.status]]),
			html('span', 'pd-verdict-text', verdict.text),
		);
		root.append(foot);
	}
	root.append(live);
	container.replaceChildren(root);

	// ---- state ---------------------------------------------------------------------------------
	// a default stage opens the panel filled; it is not announced (nothing changed for the reader)
	let state = initialState(n, defaultIndex(spec));
	// true while the panel shows only the default stage: Play then runs the whole pipeline from stage 1
	let pristine = state.index >= 0;
	let timer = 0;
	let stepStarted = 0;
	let remaining = dwell;

	function render(prev: PlayState) {
		const on = state.index;
		root.classList.toggle('has-selection', on >= 0);
		root.classList.toggle('is-playing', state.mode === 'playing');
		root.classList.toggle('is-paused', state.mode === 'paused');
		const stop = tabStop(on, n);
		nodes.forEach((b, i) => {
			b.classList.toggle('is-on', i === on);
			b.setAttribute('aria-pressed', String(i === on));
			b.tabIndex = i === stop ? 0 : -1;
		});
		for (const [to, els] of edgeEls) for (const el of els) el.classList.toggle('is-on', to === on);
		hint.classList.toggle('is-shown', on < 0);
		panes.forEach((p, i) => p.classList.toggle('is-shown', i === on));
		counter.textContent = `${on >= 0 ? pad2(on + 1) : '--'} / ${pad2(n)}`;
		const playing = state.mode === 'playing';
		playText.textContent = playing ? L.pause : L.play;
		playBtn.setAttribute('aria-pressed', String(playing));
		if (on !== prev.index && on >= 0) {
			const s = spec.stages[on];
			live.textContent = `${stageOf(on)}: ${s.title}. ${s.body}${s.watch ? ` ${L.watch}: ${s.watch}` : ''}`;
		}
	}

	function schedule(ms: number) {
		window.clearTimeout(timer);
		stepStarted = performance.now();
		remaining = ms;
		timer = window.setTimeout(() => dispatch({ type: 'tick' }), ms);
	}

	function dispatch(event: PlayEvent) {
		const prev = state;
		state = reduce(state, event);
		if (state === prev) return;
		if (state.mode === 'playing') {
			// a new stage gets the full dwell; resuming continues where the pause left off
			const resumed = prev.mode === 'paused' && prev.index === state.index;
			schedule(resumed ? remaining : dwell);
		} else {
			window.clearTimeout(timer);
			if (prev.mode === 'playing' && state.mode === 'paused') remaining = Math.max(0, remaining - (performance.now() - stepStarted));
		}
		render(prev);
	}

	// ---- events --------------------------------------------------------------------------------
	function onClick(e: MouseEvent) {
		const b = (e.target as Element).closest<HTMLButtonElement>('.pd-node');
		if (!b || !canvas.contains(b)) return;
		pristine = false;
		dispatch({ type: 'select', index: Number(b.dataset.index) });
	}
	function onKey(e: KeyboardEvent) {
		if (e.altKey || e.ctrlKey || e.metaKey) return;
		const b = (e.target as Element).closest<HTMLButtonElement>('.pd-node');
		if (!b) return;
		if (e.key === 'Escape') {
			if (state.index < 0 && state.mode === 'stopped') return;
			e.preventDefault();
			pristine = false;
			dispatch({ type: 'clear' });
			return;
		}
		const to = navigate(e.key, Number(b.dataset.index), n, spec.layout);
		if (to === null) return;
		e.preventDefault();
		pristine = false;
		dispatch({ type: 'select', index: to });
		nodes[to].focus();
	}
	function onPlay() {
		dispatch({ type: 'toggle', restart: pristine });
		pristine = false;
	}
	canvas.addEventListener('click', onClick);
	canvas.addEventListener('keydown', onKey);
	playBtn.addEventListener('click', onPlay);

	let ro: ResizeObserver | null = null;
	let frame = 0;
	if (spec.layout === 'loop') {
		const redraw = () => {
			cancelAnimationFrame(frame);
			frame = requestAnimationFrame(drawLoop);
		};
		ro = new ResizeObserver(redraw);
		ro.observe(canvas);
		for (const b of nodes) ro.observe(b);
		drawLoop();
	}
	render(state);

	return {
		select: (index) => {
			pristine = false;
			dispatch({ type: 'select', index });
		},
		play: () => dispatch({ type: 'play' }),
		pause: () => dispatch({ type: 'pause' }),
		state: () => state,
		destroy() {
			window.clearTimeout(timer);
			cancelAnimationFrame(frame);
			ro?.disconnect();
			canvas.removeEventListener('click', onClick);
			canvas.removeEventListener('keydown', onKey);
			playBtn.removeEventListener('click', onPlay);
			root.remove();
		},
	};
}
