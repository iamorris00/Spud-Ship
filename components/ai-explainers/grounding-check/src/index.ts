// "Grounded or not? Checking a claim against evidence". Vanilla TS + HTML, no dependencies.
import { button, el, fill, liveRegion } from '../../shared/util.ts';
import { CLAIMS, initial, link, noSupport, reveal, select, sentenceNumber, SENTENCES, summary, type Feedback, type GroundState } from './core.ts';

export * from './core.ts';

export interface GroundingLabels {
	claimsTitle: string;
	sourceTitle: string;
	sourceMeta: string;
	instructions: string;
	noSupport: string;
	pickClaim: string;
	selected: string;
	grounded: string;
	wrong: string;
	hasSupport: string;
	ungrounded: string;
	tag: string;
	tagHint: string;
	reveal: string;
	reset: string;
	summary: string;
	done: string;
	claims: Record<string, { text: string; why?: string }>;
	sentences: Record<string, string>;
}

export interface GroundingHandle {
	state(): GroundState;
	destroy(): void;
}

export function createGroundingCheck(root: HTMLElement, opts: { labels: GroundingLabels }): GroundingHandle {
	const L = opts.labels;
	let state = initial();
	let message = '';
	let messageKind: Feedback | '' = '';

	root.classList.add('aix', 'aix-gc');
	root.textContent = '';

	const intro = el('p', 'aix-gc-intro', L.instructions);
	const cols = el('div', 'aix-gc-cols');

	// claims
	const claimCol = el('section', 'aix-gc-col');
	claimCol.append(el('p', 'aix-label', L.claimsTitle));
	const claimList = el('ol', 'aix-gc-claims');
	const claimEls = new Map<string, { li: HTMLLIElement; btn: HTMLButtonElement; status: HTMLDivElement }>();
	CLAIMS.forEach((c) => {
		const li = el('li', 'aix-gc-claim');
		const btn = button('aix-btn aix-gc-claim-btn', L.claims[c.id]?.text ?? c.id);
		btn.setAttribute('aria-pressed', 'false');
		btn.addEventListener('click', () => {
			state = select(state, c.id);
			message = '';
			render();
		});
		const status = el('div', 'aix-gc-status');
		li.append(btn, status);
		claimList.append(li);
		claimEls.set(c.id, { li, btn, status });
	});
	const noBtn = button('aix-btn aix-gc-nosupport', L.noSupport);
	noBtn.addEventListener('click', () => {
		const r = noSupport(state);
		apply(r.state, r.feedback);
	});
	claimCol.append(claimList, noBtn);

	// source
	const srcCol = el('section', 'aix-gc-col');
	srcCol.append(el('p', 'aix-label', L.sourceTitle), el('p', 'aix-note', L.sourceMeta));
	const checking = el('p', 'aix-gc-checking');
	const srcList = el('ol', 'aix-gc-source');
	const sentEls = new Map<string, HTMLButtonElement>();
	for (const sid of SENTENCES) {
		const li = el('li');
		const b = button('aix-gc-sentence', '');
		b.append(el('span', 'aix-gc-num aix-mono', String(sentenceNumber(sid))), el('span', undefined, L.sentences[sid] ?? sid));
		b.addEventListener('click', () => {
			const r = link(state, sid);
			apply(r.state, r.feedback, sid);
		});
		li.append(b);
		srcList.append(li);
		sentEls.set(sid, b);
	}
	srcCol.append(checking, srcList);
	cols.append(claimCol, srcCol);

	const feedback = el('p', 'aix-gc-feedback');
	feedback.setAttribute('aria-live', 'polite');
	const bottom = el('div', 'aix-row aix-gc-bottom');
	const sum = el('p', 'aix-mono aix-gc-summary');
	const revealBtn = button('aix-btn', L.reveal);
	const resetBtn = button('aix-btn', L.reset);
	revealBtn.addEventListener('click', () => {
		state = reveal(state);
		message = '';
		render(true);
	});
	resetBtn.addEventListener('click', () => {
		state = initial();
		message = '';
		render();
	});
	bottom.append(sum, revealBtn, resetBtn);
	const done = el('p', 'aix-callout aix-gc-done', L.done);
	const live = liveRegion();
	root.append(intro, cols, feedback, bottom, done, live);

	function apply(next: GroundState, fb: Feedback, sid?: string): void {
		const id = state.selected;
		state = next;
		messageKind = fb;
		const n = sid ? sentenceNumber(sid) : 0;
		message =
			fb === 'noClaim'
				? L.pickClaim
				: fb === 'grounded'
					? fill(L.grounded, { n })
					: fb === 'wrong'
						? fill(L.wrong, { n })
						: fb === 'hasSupport'
							? L.hasSupport
							: fb === 'ungrounded' && id
								? `${L.ungrounded}. ${L.claims[id]?.why ?? ''}`
								: '';
		// move on to the next open claim once this one is settled
		if ((fb === 'grounded' || fb === 'ungrounded') && id) {
			const order = CLAIMS.map((c) => c.id);
			const after = [...order.slice(order.indexOf(id) + 1), ...order.slice(0, order.indexOf(id))];
			const nextOpen = after.find((c) => state.claims[c].status === 'open');
			state = nextOpen ? select(state, nextOpen) : { ...state, selected: null };
		}
		render(true);
	}

	function render(announce = false): void {
		const evidence = new Map<string, number[]>();
		CLAIMS.forEach((c, i) => {
			const cs = state.claims[c.id];
			if (cs.status === 'grounded' && cs.sentence) evidence.set(cs.sentence, [...(evidence.get(cs.sentence) ?? []), i + 1]);
		});
		for (const c of CLAIMS) {
			const { li, btn, status } = claimEls.get(c.id)!;
			const cs = state.claims[c.id];
			btn.setAttribute('aria-pressed', String(state.selected === c.id));
			li.className = `aix-gc-claim aix-gc-${cs.status}`;
			status.textContent = '';
			if (cs.status === 'grounded' && cs.sentence) status.append(el('span', 'aix-gc-ok', `✓ ${fill(L.grounded, { n: sentenceNumber(cs.sentence) })}`));
			if (cs.status === 'ungrounded') {
				const tag = el('span', 'aix-tag', L.tag);
				tag.title = L.tagHint;
				const why = L.claims[c.id]?.why;
				status.append(tag, ' ', el('strong', undefined, L.ungrounded), why ? ` · ${why}` : '');
			}
		}
		for (const [sid, b] of sentEls) {
			const sel = state.selected ? state.claims[state.selected] : undefined;
			b.classList.toggle('aix-gc-evidence', evidence.has(sid));
			b.classList.toggle('aix-gc-current', !!sel && sel.sentence === sid);
			b.disabled = false;
		}
		const sc = state.selected ? L.claims[state.selected]?.text : '';
		checking.textContent = sc ? fill(L.selected, { claim: sc }) : L.pickClaim;
		noBtn.disabled = !state.selected || state.claims[state.selected].status !== 'open';
		feedback.textContent = message;
		feedback.className = `aix-gc-feedback aix-gc-fb-${messageKind || 'none'}`;
		const s = summary(state);
		sum.textContent = fill(L.summary, { g: s.g, u: s.u, o: s.o });
		done.hidden = s.o > 0;
		if (announce) live.textContent = `${message} ${sum.textContent}`.trim();
	}

	state = select(state, CLAIMS[0].id);
	render();

	return {
		state: () => state,
		destroy() {
			root.textContent = '';
		},
	};
}
