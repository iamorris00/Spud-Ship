// "Tokens and the context window: the agent's mud pit". Vanilla TS + HTML, no dependencies.
import { button, el, fill, liveRegion, num, type Lang } from '../../shared/util.ts';
import { buildItems, CAPACITY, charCount, estimateTokens, fitContext, tokensOf, type FitResult, type ItemId, type PitContent, type PitItem } from './core.ts';

export * from './core.ts';

export interface ContextPitLabels {
	palette: string;
	paletteHint: string;
	pitAria: string;
	capacity: string;
	counter: string;
	counterNote: string;
	rate: string;
	preview: string;
	previewEmpty: string;
	previewMeta: string;
	previewMore: string;
	otherLang: string;
	pinned: string;
	status: Record<'out' | 'kept' | 'summarized' | 'truncated' | 'dropped', string>;
	overflowTitle: string;
	overflowNone: string;
	spill: string;
	summarized: string;
	truncated: string;
	dropped: string;
	policy: string;
	liveOk: string;
	liveOver: string;
	reset: string;
	names: Record<ItemId, string>;
}

export interface ContextPitOptions {
	lang: Lang;
	labels: ContextPitLabels;
	content: Omit<PitContent, 'lang'>;
	/** The same message in the other language, to compare token counts. */
	otherMessage?: { text: string; lang: Lang };
	capacity?: number;
}

export interface ContextPitHandle {
	add(id: ItemId): void;
	remove(id: ItemId): void;
	state(): FitResult;
	destroy(): void;
}

const PREVIEW_LINES = 14;

export function createContextPit(root: HTMLElement, opts: ContextPitOptions): ContextPitHandle {
	const { lang, labels: L } = opts;
	const cap = opts.capacity ?? CAPACITY;
	const all = buildItems({ ...opts.content, lang });
	const byId = new Map(all.map((it) => [it.id, it]));
	let order: ItemId[] = [];
	let previewId: ItemId | null = null;
	let entering: ItemId | null = null;
	let fit: FitResult = fitContext([], cap);
	const n = (v: number) => num(v, lang);

	root.classList.add('aix', 'aix-pit');
	root.textContent = '';

	// counter
	const head = el('div', 'aix-pit-head');
	const counter = el('p', 'aix-pit-counter');
	const counterVal = el('span', 'aix-pit-count');
	const counterNote = el('span', 'aix-pit-approx', L.counterNote);
	counter.append(counterVal, ' ', counterNote);
	const gauge = el('div', 'aix-pit-gauge');
	gauge.setAttribute('role', 'presentation');
	const gaugeFill = el('div', 'aix-pit-gauge-fill');
	gauge.append(gaugeFill);
	head.append(counter, gauge);

	// pit
	const body = el('div', 'aix-pit-body');
	const pitWrap = el('div', 'aix-pit-wrap');
	const capLabel = el('p', 'aix-pit-cap', fill(L.capacity, { cap: n(cap) }));
	const tank = el('div', 'aix-pit-tank');
	tank.setAttribute('role', 'img');
	tank.setAttribute('aria-label', L.pitAria);
	const spill = el('div', 'aix-pit-spill');
	spill.hidden = true;
	const layers = el('div', 'aix-pit-layers');
	tank.append(layers);
	const capRow = el('div', 'aix-pit-caprow');
	capRow.append(capLabel, spill);
	pitWrap.append(capRow, tank);

	// palette
	const palWrap = el('div', 'aix-pit-palette');
	palWrap.append(el('p', 'aix-label', L.palette), el('p', 'aix-note', L.paletteHint));
	const list = el('ul', 'aix-pit-list');
	const rows = new Map<ItemId, { btn: HTMLButtonElement; status: HTMLSpanElement; tokens: HTMLSpanElement }>();
	all.forEach((it, i) => {
		const li = el('li');
		const btn = button('aix-btn aix-pit-item', '');
		btn.setAttribute('aria-pressed', 'false');
		btn.style.setProperty('--aix-layer', `var(--aix-pit-c${i})`);
		const sw = el('span', 'aix-pit-swatch');
		sw.setAttribute('aria-hidden', 'true');
		const name = el('span', 'aix-pit-name', L.names[it.id]);
		const tokens = el('span', 'aix-pit-tokens', `≈ ${n(tokensOf(it))}`);
		const status = el('span', 'aix-pit-status');
		btn.append(sw, name, tokens, status);
		if (it.pinned) btn.append(el('span', 'aix-pit-pin', L.pinned));
		btn.addEventListener('click', () => toggle(it.id));
		li.append(btn);
		list.append(li);
		rows.set(it.id, { btn, status, tokens });
	});
	const resetBtn = button('aix-btn aix-pit-reset', L.reset);
	resetBtn.addEventListener('click', () => {
		order = [];
		previewId = null;
		render();
	});
	palWrap.append(list, resetBtn);
	body.append(pitWrap, palWrap);

	// overflow
	const over = el('div', 'aix-pit-over');
	const overTitle = el('p', 'aix-label', L.overflowTitle);
	const overList = el('ul', 'aix-pit-over-list');
	over.append(overTitle, overList);

	// preview
	const prev = el('div', 'aix-pit-preview');
	const prevTitle = el('p', 'aix-label', L.preview);
	const prevName = el('p', 'aix-pit-prev-name');
	const prevMeta = el('p', 'aix-note');
	const prevPre = el('pre', 'aix-pit-pre');
	prevPre.tabIndex = 0;
	const prevOther = el('p', 'aix-note');
	prev.append(prevTitle, prevName, prevMeta, prevPre, prevOther);

	const notes = el('div', 'aix-pit-notes');
	notes.append(el('p', 'aix-note', L.rate), el('p', 'aix-note', L.policy));
	const live = liveRegion();

	root.append(head, body, over, prev, notes, live);

	function toggle(id: ItemId): void {
		if (order.includes(id)) {
			order = order.filter((x) => x !== id);
			if (previewId === id) previewId = order[order.length - 1] ?? null;
		} else {
			order = [...order, id];
			previewId = id;
			entering = id;
		}
		render(true);
	}

	function render(announce = false): void {
		const items = order.map((id) => byId.get(id) as PitItem);
		fit = fitContext(items, cap);
		const fitById = new Map(fit.items.map((f) => [f.id, f]));

		counterVal.textContent = fill(L.counter, { used: n(fit.used), cap: n(cap) });
		gaugeFill.style.transform = `scaleX(${Math.min(1, fit.used / cap).toFixed(4)})`;
		root.classList.toggle('aix-pit-full', fit.overflowed);

		// layers, bottom = first added
		layers.textContent = '';
		for (const f of fit.items) {
			if (f.status === 'dropped' || f.tokens === 0) continue;
			const idx = all.findIndex((x) => x.id === f.id);
			const layer = el('div', `aix-pit-layer aix-pit-${f.status}`);
			layer.style.setProperty('--aix-layer', `var(--aix-pit-c${idx})`);
			layer.style.height = `${(f.tokens / cap) * 100}%`;
			if (f.id === entering) layer.classList.add('aix-pit-enter');
			if (f.tokens / cap > 0.07) layer.append(el('span', 'aix-pit-layer-label', L.names[f.id]));
			layers.append(layer);
		}
		const spilled = fit.original - cap;
		spill.hidden = spilled <= 0;
		spill.textContent = spilled > 0 ? fill(L.spill, { n: n(spilled) }) : '';

		// palette
		for (const it of all) {
			const r = rows.get(it.id)!;
			const f = fitById.get(it.id);
			r.btn.setAttribute('aria-pressed', String(!!f));
			const st = f ? f.status : 'out';
			r.status.textContent = L.status[st];
			r.status.className = `aix-pit-status aix-pit-st-${st}`;
		}

		// overflow list
		overList.textContent = '';
		const lost = fit.items.filter((f) => f.status !== 'kept');
		if (!lost.length) overList.append(el('li', 'aix-note', L.overflowNone));
		for (const f of lost) {
			const item = L.names[f.id];
			let text = '';
			if (f.status === 'summarized') text = fill(L.summarized, { item, from: n(f.original), to: n(f.tokens) });
			else if (f.status === 'dropped') text = fill(L.dropped, { item });
			else if (f.cut)
				text = fill(L.truncated, {
					item,
					head: n(f.cut.head),
					tailFrom: n(f.cut.tailFrom),
					total: n(f.cut.total),
					gapFrom: n(f.cut.head + 1),
					gapTo: n(f.cut.tailFrom - 1),
				});
			overList.append(el('li', `aix-pit-lost aix-pit-lost-${f.status}`, text));
		}

		// preview
		const p = previewId ? byId.get(previewId) : undefined;
		if (!p) {
			prevName.textContent = '';
			prevMeta.textContent = L.previewEmpty;
			prevPre.textContent = '';
			prevPre.hidden = true;
			prevOther.hidden = true;
		} else {
			prevName.textContent = L.names[p.id];
			prevMeta.textContent = fill(L.previewMeta, { chars: n(charCount(p.text)), tokens: n(tokensOf(p)) });
			const lines = p.text.split('\n');
			const shown = lines.slice(0, PREVIEW_LINES).join('\n');
			prevPre.textContent = lines.length > PREVIEW_LINES ? `${shown}\n${fill(L.previewMore, { n: n(lines.length - PREVIEW_LINES) })}` : shown;
			prevPre.hidden = false;
			const o = opts.otherMessage;
			prevOther.hidden = !(p.id === 'message' && o);
			if (p.id === 'message' && o) {
				const oc = o.lang === 'es' ? 3 : 4;
				prevOther.textContent = fill(L.otherLang, { chars: n(charCount(o.text)), tokens: n(estimateTokens(o.text, oc)) });
			}
		}

		entering = null;
		if (announce) {
			const changed = lost.length;
			live.textContent = changed
				? fill(L.liveOver, { used: n(fit.used), cap: n(cap), n: changed })
				: fill(L.liveOk, { used: n(fit.used), cap: n(cap) });
		}
	}

	render();

	return {
		add(id) {
			if (!order.includes(id)) toggle(id);
		},
		remove(id) {
			if (order.includes(id)) toggle(id);
		},
		state: () => fit,
		destroy() {
			root.textContent = '';
		},
	};
}
