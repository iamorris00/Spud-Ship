// "Embeddings and retrieval: finding the right rule". Vanilla TS + SVG, no dependencies.
import { button, el, fill, liveRegion, nextId, num, svg, type Lang } from '../../shared/util.ts';
import { search, validateModel, type RetrievalModel, type SearchResult } from './core.ts';

export * from './core.ts';

export interface RetrievalLabels {
	pick: string;
	type: string;
	search: string;
	placeholder: string;
	showJur: string;
	onlyHome: string;
	home: string;
	results: string;
	match: string;
	rank: string;
	wrongJur: string;
	noMatch: string;
	mapAria: string;
	query: string;
	projectionNote: string;
	methodNote: string;
	illustrative: string;
	illustrativeTag: string;
	tag: string;
	tag: string;
	live: string;
	liveWrong: string;
	invalid: string;
	jurisdictions: Record<string, string>;
	questions: Record<string, string>;
	chunks: Record<string, string>;
}

export interface RetrievalOptions {
	lang: Lang;
	labels: RetrievalLabels;
}

export interface RetrievalHandle {
	ask(text: string): SearchResult | null;
	setShowJurisdiction(on: boolean): void;
	setOnlyHome(on: boolean): void;
	destroy(): void;
}

const W = 400;
const H = 280;
const PAD = 18;
const JUR_CLASS = ['aix-ret-j0', 'aix-ret-j1', 'aix-ret-j2', 'aix-ret-j3'];

export function createRetrievalMap(root: HTMLElement, data: unknown, opts: RetrievalOptions): RetrievalHandle {
	const L = opts.labels;
	const lang = opts.lang;
	if (!validateModel(data)) {
		root.textContent = L.invalid;
		return { ask: () => null, setShowJurisdiction() {}, setOnlyHome() {}, destroy() {} };
	}
	const m: RetrievalModel = data;
	const jurs = [...new Set(m.chunks.map((c) => c.jurisdiction))];
	const jurIdx = new Map(jurs.map((j, i) => [j, i]));
	const homeName = L.jurisdictions[m.home] ?? m.home;
	let showJur = false;
	let onlyHome = false;
	let current: { text: string; preset?: string } | null = null;
	let result: SearchResult | null = null;

	const xs = m.chunks.map((c) => c.x);
	const ys = m.chunks.map((c) => c.y);
	const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
	const sx = (v: number) => PAD + ((Math.min(Math.max(v, x0), x1) - x0) / (x1 - x0 || 1)) * (W - 2 * PAD);
	const sy = (v: number) => H - PAD - ((Math.min(Math.max(v, y0), y1) - y0) / (y1 - y0 || 1)) * (H - 2 * PAD);

	root.classList.add('aix', 'aix-ret');
	root.textContent = '';

	const top = el('p', 'aix-ret-top');
	const ill = el('span', 'aix-ret-ill', L.illustrativeTag);
	top.append(ill, ' ', L.illustrative, ' ', el('strong', undefined, fill(L.home, { home: homeName })));

	// questions
	const qWrap = el('div', 'aix-ret-questions');
	qWrap.append(el('p', 'aix-label', L.pick));
	const qList = el('div', 'aix-ret-qlist');
	const qBtns = new Map<string, HTMLButtonElement>();
	for (const q of m.questions) {
		const b = button('aix-btn aix-ret-q', L.questions[q] ?? q);
		b.setAttribute('aria-pressed', 'false');
		b.addEventListener('click', () => run(L.questions[q] ?? q, q));
		qBtns.set(q, b);
		qList.append(b);
	}
	const form = el('form', 'aix-ret-form');
	const inputId = nextId('aix-ret-q');
	const inLabel = el('label', 'aix-label', L.type);
	inLabel.htmlFor = inputId;
	const input = el('input', 'aix-ret-input');
	input.type = 'search';
	input.id = inputId;
	input.placeholder = L.placeholder;
	input.autocomplete = 'off';
	const go = el('button', 'aix-btn', L.search);
	go.type = 'submit';
	const inRow = el('div', 'aix-ret-inrow');
	inRow.append(input, go);
	form.append(inLabel, inRow);
	form.addEventListener('submit', (e) => {
		e.preventDefault();
		if (input.value.trim()) run(input.value.trim());
	});
	qWrap.append(qList, form);

	// toggles
	const toggles = el('div', 'aix-row');
	const mkCheck = (text: string, onChange: (v: boolean) => void) => {
		const id = nextId('aix-ret-t');
		const lab = el('label', 'aix-check');
		lab.htmlFor = id;
		const box = el('input');
		box.type = 'checkbox';
		box.id = id;
		box.addEventListener('change', () => onChange(box.checked));
		lab.append(box, el('span', undefined, text));
		toggles.append(lab);
		return box;
	};
	const jurBox = mkCheck(L.showJur, (v) => {
		showJur = v;
		render();
	});
	const homeBox = mkCheck(fill(L.onlyHome, { home: homeName }), (v) => {
		onlyHome = v;
		if (current) run(current.text, current.preset);
		else render();
	});

	// map
	const s = svg('svg', { viewBox: `0 0 ${W} ${H}`, class: 'aix-ret-svg', role: 'img', 'aria-label': L.mapAria });
	s.append(svg('rect', { x: 0.5, y: 0.5, width: W - 1, height: H - 1, class: 'aix-ret-frame' }));
	const lines = svg('g');
	const pts = svg('g');
	const marks: SVGElement[] = [];
	for (const c of m.chunks) {
		const g = svg('g', { class: 'aix-ret-pt' });
		const t = svg('title');
		t.textContent = `${c.id}: ${L.chunks[c.id] ?? ''}`;
		g.append(t);
		pts.append(g);
		marks.push(g);
	}
	const labelsG = svg('g');
	const qMark = svg('g', { class: 'aix-ret-qmark' });
	s.append(lines, pts, labelsG, qMark);
	const legend = el('p', 'aix-ret-legend');

	const resTitle = el('p', 'aix-label', L.results);
	const list = el('ol', 'aix-ret-results');
	const empty = el('p', 'aix-callout aix-ret-empty', L.noMatch);
	empty.hidden = true;
	const notes = el('div', 'aix-ret-notes');
	notes.append(el('p', 'aix-note', fill(L.projectionNote, { dims: num(m.vocab.length, lang) })), el('p', 'aix-note', L.methodNote));
	const live = liveRegion();

	const mapCol = el('div', 'aix-ret-mapcol');
	mapCol.append(s, legend);
	const resCol = el('div', 'aix-ret-rescol');
	resCol.append(resTitle, empty, list);
	const body = el('div', 'aix-ret-body');
	body.append(mapCol, resCol);
	root.append(top, qWrap, toggles, body, notes, live);

	function shape(g: SVGElement, j: string, x: number, y: number, r: number): void {
		g.querySelectorAll('circle, rect, polygon').forEach((n) => n.remove());
		const k = showJur ? (jurIdx.get(j) ?? 0) : -1;
		let node: SVGElement;
		if (k === 1) node = svg('rect', { x: x - r, y: y - r, width: 2 * r, height: 2 * r });
		else if (k === 2) node = svg('polygon', { points: `${x},${y - r * 1.25} ${x + r * 1.15},${y + r * 0.85} ${x - r * 1.15},${y + r * 0.85}` });
		else node = svg('circle', { cx: x, cy: y, r });
		g.append(node);
	}

	function render(announce = false): void {
		const hits = result?.hits ?? [];
		const rank = new Map(hits.map((h, i) => [h.id, i]));
		m.chunks.forEach((c, i) => {
			const g = marks[i];
			const hit = rank.has(c.id);
			const wrong = hit && c.jurisdiction !== m.home;
			g.setAttribute(
				'class',
				['aix-ret-pt', showJur ? JUR_CLASS[(jurIdx.get(c.jurisdiction) ?? 0) % 4] : '', hit ? 'aix-ret-hit' : '', hit && showJur && wrong ? 'aix-ret-wrong' : '', onlyHome && c.jurisdiction !== m.home ? 'aix-ret-off' : '']
					.filter(Boolean)
					.join(' '),
			);
			shape(g, c.jurisdiction, sx(c.x), sy(c.y), hit ? 6.5 : 4.2);
		});

		lines.textContent = '';
		labelsG.textContent = '';
		qMark.textContent = '';
		if (result && current) {
			const [qx, qy] = [sx(result.point[0]), sy(result.point[1])];
			for (const h of hits) {
				const c = m.chunks.find((x) => x.id === h.id)!;
				const wrong = showJur && h.jurisdiction !== m.home;
				lines.append(svg('line', { x1: qx, y1: qy, x2: sx(c.x), y2: sy(c.y), class: `aix-ret-line${wrong ? ' aix-ret-line-wrong' : ''}` }));
				const tx = svg('text', { x: sx(c.x) + 8, y: sy(c.y) - 7, class: 'aix-ret-rank' });
				tx.textContent = String((rank.get(h.id) ?? 0) + 1);
				labelsG.append(tx);
			}
			qMark.append(svg('rect', { x: qx - 6, y: qy - 6, width: 12, height: 12, transform: `rotate(45 ${qx} ${qy})` }));
			const ql = svg('text', { x: qx, y: qy + 20, 'text-anchor': 'middle', class: 'aix-ret-qlabel' });
			ql.textContent = L.query;
			qMark.append(ql);
		}

		legend.textContent = '';
		legend.hidden = !showJur;
		jurs.forEach((j, i) => {
			const k = el('span', `aix-ret-key aix-ret-key${i % 4}`, `${L.jurisdictions[j] ?? j}${j === m.home ? ' ★' : ''}`);
			legend.append(k);
		});

		list.textContent = '';
		empty.hidden = !(result && result.empty);
		for (const [i, h] of hits.entries()) {
			const li = el('li', 'aix-ret-item');
			const wrong = showJur && h.jurisdiction !== m.home;
			if (wrong) li.classList.add('aix-ret-item-wrong');
			const head = el('p', 'aix-ret-item-head aix-mono');
			head.append(el('strong', undefined, fill(L.rank, { n: i + 1 })), ` ${h.id}`);
			if (showJur) head.append(` · ${L.jurisdictions[h.jurisdiction] ?? h.jurisdiction}`);
			const bar = el('span', 'aix-ret-bar');
			bar.setAttribute('aria-hidden', 'true');
			const fillBar = el('span', 'aix-ret-bar-fill');
			fillBar.style.width = `${Math.round(h.sim * 100)}%`;
			bar.append(fillBar);
			head.append(' ', bar, ` ${fill(L.match, { s: num(h.sim, lang, 2) })}`);
			li.append(head, el('p', 'aix-ret-text', L.chunks[h.id] ?? h.id));
			if (wrong) {
				const w = el('p', 'aix-ret-warn');
				w.append(el('span', 'aix-tag', L.tag), ` ${fill(L.wrongJur, { jur: L.jurisdictions[h.jurisdiction] ?? h.jurisdiction })}`);
				li.append(w);
			}
			list.append(li);
		}
		for (const [q, b] of qBtns) b.setAttribute('aria-pressed', String(current?.preset === q));

		if (announce && result) {
			const w = hits.filter((h) => h.jurisdiction !== m.home).length;
			live.textContent = result.empty ? L.noMatch : showJur && w ? fill(L.liveWrong, { n: hits.length, w }) : fill(L.live, { n: hits.length });
		}
	}

	function run(text: string, preset?: string): SearchResult {
		current = { text, preset };
		if (!preset) for (const b of qBtns.values()) b.setAttribute('aria-pressed', 'false');
		result = search(m, text, { only: onlyHome ? m.home : undefined });
		render(true);
		return result;
	}

	// start with the first preset question so the map shows retrieval straight away
	if (m.questions[0]) {
		current = { text: L.questions[m.questions[0]] ?? m.questions[0], preset: m.questions[0] };
		result = search(m, current.text);
	}
	render();

	return {
		ask: (text) => run(text),
		setShowJurisdiction(on) {
			showJur = on;
			jurBox.checked = on;
			render();
		},
		setOnlyHome(on) {
			onlyHome = on;
			homeBox.checked = on;
			if (current) run(current.text, current.preset);
			else render();
		},
		destroy() {
			root.textContent = '';
		},
	};
}
