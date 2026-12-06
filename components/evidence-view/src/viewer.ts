// Browser behaviour for markup made by renderEvidence: select a claim (click, Enter, Space, arrow keys),
// preview one on hover or focus, highlight its spans in the source and scroll the source panel (never the page).
import { type Claim, type EvidenceDoc, allClaims, spansOn, step } from './core.ts';
import { type RenderOptions, lineClasses, renderEvidence, renderLineText, resolveLabels, statusText } from './render.ts';

export interface EvidenceViewHandle {
	select(id: string): void;
	readonly selected: string;
	destroy(): void;
}

export function mountEvidenceView(root: HTMLElement, doc: EvidenceDoc, options: RenderOptions): EvidenceViewHandle {
	const labels = resolveLabels(options.labels);
	const claims = allClaims(doc);
	const byId = new Map(claims.map((c) => [c.id, c]));
	const buttons = [...root.querySelectorAll<HTMLButtonElement>('[data-ev-claim]')];
	const panel = root.querySelector<HTMLElement>('[data-ev-panel]');
	const status = root.querySelector<HTMLElement>('[data-ev-status]');
	const lineEl = new Map<string, HTMLElement>();
	for (const li of root.querySelectorAll<HTMLElement>('[data-ev-line]')) lineEl.set(`${li.dataset.evSrc}\n${li.dataset.evLine}`, li);
	const textOf = new Map<string, string>();
	for (const s of doc.sources) for (const l of s.lines) textOf.set(`${s.id}\n${l.n}`, l.text);

	const initial = buttons.find((b) => b.getAttribute('aria-pressed') === 'true')?.dataset.evClaim;
	let selected = initial && byId.has(initial) ? initial : claims[0]?.id ?? '';
	let shown: Claim | undefined;
	let painted = new Set<string>();
	const reduced = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;

	function paint(claim: Claim | undefined) {
		if (claim === shown) return;
		const next = new Set((claim?.spans ?? []).map((s) => `${s.source}\n${s.line}`));
		for (const key of new Set([...painted, ...next])) {
			const li = lineEl.get(key);
			if (!li) continue;
			const [src, n] = key.split('\n');
			const spans = spansOn(claim, src, Number(n));
			li.className = ['ev-line', ...lineClasses(spans)].join(' ');
			const lt = li.querySelector<HTMLElement>('.ev-lt');
			if (lt) lt.innerHTML = renderLineText(textOf.get(key) ?? '', spans);
			if (next.has(key)) li.hidden = false; // a span inside a fold opens that line
		}
		painted = next;
		shown = claim;
	}

	function scrollToMarks(smooth: boolean) {
		if (!panel || panel.scrollHeight <= panel.clientHeight + 1) return;
		const target =
			panel.querySelector<HTMLElement>('.ev-m--quote') ??
			panel.querySelector<HTMLElement>('.ev-m') ??
			panel.querySelector<HTMLElement>('.ev-line--cited, .ev-line--context');
		if (!target) return;
		const top = target.getBoundingClientRect().top - panel.getBoundingClientRect().top + panel.scrollTop;
		// keep the mark in the upper third, with the context above it visible
		const want = Math.max(0, top - panel.clientHeight / 3);
		panel.scrollTo({ top: want, behavior: smooth && !reduced() ? 'smooth' : 'auto' });
	}

	function show(id: string | undefined, smooth = true) {
		const claim = id ? byId.get(id) : undefined;
		if (claim === shown) return;
		paint(claim);
		scrollToMarks(smooth);
	}

	function select(id: string, opts: { focus?: boolean; smooth?: boolean } = {}) {
		if (!byId.has(id)) return;
		selected = id;
		for (const b of buttons) b.setAttribute('aria-pressed', String(b.dataset.evClaim === id));
		if (status) status.textContent = statusText(doc, byId.get(id)!, options.lang, labels);
		show(id, opts.smooth ?? true);
		if (opts.focus) buttons.find((b) => b.dataset.evClaim === id)?.focus();
	}

	const ac = new AbortController();
	const on = { signal: ac.signal };
	buttons.forEach((b, i) => {
		const id = b.dataset.evClaim!;
		b.addEventListener('click', () => select(id), on);
		b.addEventListener('keydown', (e) => {
			const j = step(e.key, i, buttons.length);
			if (j === null) return;
			e.preventDefault();
			select(buttons[j].dataset.evClaim!, { focus: true });
		}, on);
		b.addEventListener('mouseenter', () => show(id), on);
		b.addEventListener('mouseleave', () => show(selected), on);
		b.addEventListener('focus', () => show(id), on);
		b.addEventListener('blur', () => show(selected), on);
	});
	root.addEventListener('click', (e) => {
		const btn = (e.target as Element).closest<HTMLButtonElement>('[data-ev-fold]');
		if (!btn) return;
		const li = btn.closest('li');
		let el = li?.nextElementSibling as HTMLElement | null;
		while (el && el.hasAttribute('data-ev-line') && el.hidden) {
			el.hidden = false;
			el = el.nextElementSibling as HTMLElement | null;
		}
		const first = li?.nextElementSibling as HTMLElement | null;
		li?.remove();
		first?.setAttribute('tabindex', '-1');
		first?.focus({ preventScroll: true });
	}, on);

	// The server already painted the first claim; record that and bring its span into view.
	shown = undefined;
	painted = new Set(claims.flatMap((c) => c.spans.map((s) => `${s.source}\n${s.line}`)));
	paint(byId.get(selected));
	scrollToMarks(false);
	root.classList.add('ev--live');

	return {
		select: (id: string) => select(id),
		get selected() {
			return selected;
		},
		destroy: () => ac.abort(),
	};
}

/** Render into an empty element and attach behaviour (for pages that do not render at build time). */
export function createEvidenceView(el: HTMLElement, doc: EvidenceDoc, options: RenderOptions): EvidenceViewHandle {
	el.innerHTML = renderEvidence(doc, options);
	return mountEvidenceView(el.querySelector<HTMLElement>('.ev')!, doc, options);
}
