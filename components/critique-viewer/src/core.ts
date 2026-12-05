// Pure logic of the critique viewer: the critique.json contract (labs/README.md), line → mistake
// matching, the find / hint / answer state machine and the gallery tag filter. No DOM.

export type Lang = 'en' | 'es';
export const TAGS = ['CODE', 'ENG', 'STAT', 'AI'] as const;
export type Tag = (typeof TAGS)[number];

export interface Bilingual {
	en: string;
	es: string;
}

export interface Turn {
	id: string;
	role: 'user' | 'agent' | 'tool' | string;
	/** `code`: a file the agent wrote; `tool`: a command and its output; absent: a chat message. */
	kind?: 'code' | 'tool' | 'text' | string;
	text?: Bilingual;
	file?: string;
	code?: { lang?: string; content: string };
	command?: string;
	output?: string;
}

export interface Mistake {
	id: string;
	tag: Tag;
	turn: string;
	/** 1-based line numbers inside the turn's code.content. Empty or absent: the whole turn. */
	lines?: number[];
	title: Bilingual;
	hints?: Bilingual[];
	answer: Bilingual;
	why_it_matters: Bilingual;
	fix: Bilingual;
}

export interface Critique {
	lab: string;
	provenance: 'recorded' | 'authored' | string;
	provenance_note?: string;
	title: Bilingual;
	mistake_count: number;
	turns: Turn[];
	mistakes: Mistake[];
	discussion?: Bilingual;
}

export type TurnKind = 'user' | 'agent' | 'code' | 'tool';

export function turnKind(turn: Turn): TurnKind {
	if (turn.kind === 'code' || turn.code) return 'code';
	if (turn.kind === 'tool' || turn.role === 'tool' || turn.command !== undefined) return 'tool';
	return turn.role === 'user' ? 'user' : 'agent';
}

export function codeLines(content: string): string[] {
	return content.replace(/\r\n?/g, '\n').split('\n');
}

/** "0.1" → "0-1" (URL slug, same rule as the lesson pages). */
export function labSlug(labId: string): string {
	return labId.replace(/\./g, '-');
}

/** What the learner flagged: a whole turn, or one line of a code turn. */
export interface Target {
	turn: string;
	line?: number;
}

/**
 * Mistakes a flag lands on. A mistake matches when the turn is the same and either the mistake
 * has no `lines` (it covers the whole turn) or the flagged line is one of its `lines`.
 */
export function mistakesAt(critique: Critique, target: Target): Mistake[] {
	return critique.mistakes.filter((m) => {
		if (m.turn !== target.turn) return false;
		if (!m.lines || m.lines.length === 0) return true;
		return target.line !== undefined && m.lines.includes(target.line);
	});
}

export type Status = 'open' | 'found' | 'shown';

export interface CritiqueState {
	status: Record<string, Status>;
	/** Hints revealed per mistake. */
	hints: Record<string, number>;
}

export function initialState(critique: Critique): CritiqueState {
	const status: Record<string, Status> = {};
	const hints: Record<string, number> = {};
	for (const m of critique.mistakes) {
		status[m.id] = 'open';
		hints[m.id] = 0;
	}
	return { status, hints };
}

export type FlagOutcome = 'found' | 'already' | 'miss';

/** Flag a turn or line. Wrong flags cost nothing: the state only changes when a mistake is found. */
export function flag(
	state: CritiqueState,
	critique: Critique,
	target: Target,
): { state: CritiqueState; outcome: FlagOutcome; mistakes: Mistake[] } {
	const hit = mistakesAt(critique, target);
	const fresh = hit.filter((m) => state.status[m.id] === 'open');
	if (fresh.length === 0) return { state, outcome: hit.length ? 'already' : 'miss', mistakes: hit };
	const status = { ...state.status };
	for (const m of fresh) status[m.id] = 'found';
	return { state: { ...state, status }, outcome: 'found', mistakes: fresh };
}

export type NextAction = { kind: 'hint'; n: number } | { kind: 'answer' } | null;

/** The one button an unfound mistake offers next: Hint 1, Hint 2, …, then Show answer. */
export function nextAction(state: CritiqueState, mistake: Mistake): NextAction {
	if (state.status[mistake.id] !== 'open') return null;
	const shown = state.hints[mistake.id] ?? 0;
	const total = mistake.hints?.length ?? 0;
	return shown < total ? { kind: 'hint', n: shown + 1 } : { kind: 'answer' };
}

export function advance(state: CritiqueState, mistake: Mistake): CritiqueState {
	const next = nextAction(state, mistake);
	if (!next) return state;
	if (next.kind === 'hint') return { ...state, hints: { ...state.hints, [mistake.id]: next.n } };
	return { ...state, status: { ...state.status, [mistake.id]: 'shown' } };
}

export function progress(state: CritiqueState, critique: Critique) {
	const total = critique.mistakes.length;
	let found = 0;
	let shown = 0;
	for (const m of critique.mistakes) {
		if (state.status[m.id] === 'found') found++;
		else if (state.status[m.id] === 'shown') shown++;
	}
	return { total, found, shown, remaining: total - found - shown, complete: found + shown === total };
}

/** Distinct tags of a critique, in the course order CODE, ENG, STAT, AI. */
export function critiqueTags(critique: Pick<Critique, 'mistakes'>): Tag[] {
	const present = new Set(critique.mistakes.map((m) => m.tag));
	return TAGS.filter((t) => present.has(t));
}

/**
 * Gallery filter. No tag selected: every card. Otherwise a card stays when it has at least one
 * of the selected tags (multi-select widens the view: CODE + STAT shows both kinds).
 */
export function filterByTags<T extends { tags: readonly string[] }>(cards: readonly T[], selected: Iterable<string>): T[] {
	const want = new Set(selected);
	if (want.size === 0) return [...cards];
	return cards.filter((c) => c.tags.some((t) => want.has(t)));
}

export function escapeHtml(s: string): string {
	return s.replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch]!);
}

/** "{n} mistakes to find" with one/other plural forms. */
export function plural(forms: { one: string; other: string }, n: number): string {
	return (n === 1 ? forms.one : forms.other).replace('{n}', String(n));
}

/** "14–15", "3, 7", "9". */
export function lineRange(lines: readonly number[]): string {
	const sorted = [...lines].sort((a, b) => a - b);
	const contiguous = sorted.every((v, i) => i === 0 || v === sorted[i - 1] + 1);
	if (sorted.length > 1 && contiguous) return `${sorted[0]}–${sorted[sorted.length - 1]}`;
	return sorted.join(', ');
}
