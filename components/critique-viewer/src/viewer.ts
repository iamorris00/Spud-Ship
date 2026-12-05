// DOM layer of the critique viewer: attaches "find the mistakes" behaviour to markup produced by
// renderCritique (render.ts). Buttons do the keyboard work: Tab to a line, Enter or Space flags it.
import { type Critique, type CritiqueState, advance, flag, initialState, nextAction, progress } from './core.ts';
import { type RenderOptions, renderCritique, resolveLabels } from './render.ts';

export interface CritiqueViewerHandle {
	getState(): CritiqueState;
	reset(): void;
	destroy(): void;
}

const fill = (s: string, vars: Record<string, string | number>) => s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));
const MISS_MS = 1400;

/** Render into `el` and mount. */
export function createCritiqueViewer(el: HTMLElement, critique: Critique, opts: RenderOptions): CritiqueViewerHandle {
	el.innerHTML = renderCritique(critique, opts);
	return mountCritiqueViewer(el.querySelector<HTMLElement>('.cv')!, critique, opts);
}

/** Attach behaviour to an existing `.cv` root (rendered at build time with the same critique and options). */
export function mountCritiqueViewer(root: HTMLElement, critique: Critique, opts: RenderOptions): CritiqueViewerHandle {
	const L = resolveLabels(opts.labels);
	const { lang } = opts;
	let state = initialState(critique);
	const feedback = root.querySelector<HTMLElement>('[data-cv-feedback]');
	const missTimers = new Map<HTMLElement, number>();
	const byId = new Map(critique.mistakes.map((m) => [m.id, m]));

	const linesOf = (turn: string, lines?: number[]): HTMLElement[] => {
		const sel = lines && lines.length ? lines.map((n) => `[data-cv-turn="${turn}"][data-cv-line="${n}"]`).join(',') : `[data-cv-turn="${turn}"]`;
		return [...root.querySelectorAll<HTMLElement>(sel)];
	};

	function say(msg: string, tone: 'found' | 'miss' | 'info' | '') {
		if (!feedback) return;
		feedback.textContent = msg;
		feedback.dataset.tone = tone;
	}

	function update() {
		for (const el of root.querySelectorAll<HTMLElement>('[data-cv-turn]')) delete el.dataset.status;
		for (const m of critique.mistakes) {
			const status = state.status[m.id];
			const item = root.querySelector<HTMLElement>(`[data-cv-mistake="${m.id}"]`);
			if (status !== 'open') for (const el of linesOf(m.turn, m.lines)) el.dataset.status = status;
			if (!item) continue;
			item.dataset.status = status;
			const label = item.querySelector<HTMLElement>('[data-cv-status]');
			if (label) label.textContent = status === 'found' ? L.statusFound : status === 'shown' ? L.statusShown : L.statusOpen;
			const nHints = state.hints[m.id] ?? 0;
			item.querySelectorAll<HTMLElement>('[data-cv-hint]').forEach((li) => {
				li.hidden = status !== 'open' || Number(li.dataset.cvHint) > nHints;
			});
			const btn = item.querySelector<HTMLButtonElement>('[data-cv-next]');
			const next = nextAction(state, m);
			if (btn) {
				btn.hidden = next === null;
				if (next) btn.textContent = next.kind === 'hint' ? fill(L.hint, { n: next.n }) : L.showAnswer;
			}
			const reveal = item.querySelector<HTMLElement>('.cv-reveal');
			if (reveal) reveal.hidden = status === 'open';
		}
		const p = progress(state, critique);
		const found = root.querySelector('[data-cv-found]');
		if (found) found.textContent = `${p.found} / ${p.total}`;
		const remaining = root.querySelector('[data-cv-remaining]');
		if (remaining) remaining.textContent = String(p.remaining);
		root.dataset.complete = String(p.complete);
		const locked = root.querySelector<HTMLElement>('[data-cv-locked]');
		if (locked) locked.hidden = p.complete;
		const disc = root.querySelector<HTMLElement>('[data-cv-discussion]');
		if (disc) disc.hidden = !p.complete;
	}

	function miss(el: HTMLElement) {
		clearTimeout(missTimers.get(el));
		el.dataset.miss = 'true';
		missTimers.set(
			el,
			window.setTimeout(() => {
				delete el.dataset.miss;
				missTimers.delete(el);
			}, MISS_MS),
		);
	}

	function onClick(e: Event) {
		const target = e.target as Element | null;
		const flagEl = target?.closest<HTMLElement>('[data-cv-turn]');
		if (flagEl && root.contains(flagEl)) {
			const line = flagEl.dataset.cvLine ? Number(flagEl.dataset.cvLine) : undefined;
			const before = progress(state, critique).complete;
			const r = flag(state, critique, { turn: flagEl.dataset.cvTurn!, line });
			state = r.state;
			if (r.outcome === 'found') {
				update();
				const titles = r.mistakes.map((m) => m.title[lang]).join(' · ');
				const done = !before && progress(state, critique).complete;
				say(fill(L.foundIt, { title: titles }) + (done ? ` ${L.allDone}` : ''), 'found');
			} else if (r.outcome === 'already') {
				say(L.alreadyFound, 'info');
			} else {
				miss(flagEl);
				say(L.notThisOne, 'miss');
			}
			return;
		}
		const next = target?.closest<HTMLElement>('[data-cv-next]');
		if (next && root.contains(next)) {
			const m = byId.get(next.dataset.cvNext!);
			if (!m) return;
			const before = progress(state, critique).complete;
			state = advance(state, m);
			update();
			if (state.status[m.id] === 'shown') {
				root.querySelector<HTMLElement>(`[data-cv-mistake="${m.id}"] .cv-reveal`)?.focus();
				say(!before && progress(state, critique).complete ? L.allDone : '', progress(state, critique).complete ? 'found' : '');
			}
			return;
		}
		if (target?.closest('[data-cv-reset]')) handle.reset();
	}

	root.addEventListener('click', onClick);
	update();

	const handle: CritiqueViewerHandle = {
		getState: () => state,
		reset() {
			state = initialState(critique);
			for (const [el, t] of missTimers) {
				clearTimeout(t);
				delete el.dataset.miss;
			}
			missTimers.clear();
			say('', '');
			update();
		},
		destroy() {
			root.removeEventListener('click', onClick);
			for (const t of missTimers.values()) clearTimeout(t);
		},
	};
	return handle;
}
