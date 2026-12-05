// Pure logic for "grounded or not?": which report sentence supports which claim, and the learner's checks.
// Texts live in i18n `ai.grounding`; this file holds only the structure (ids and support links).

export interface ClaimDef {
	id: string;
	/** Sentences that support the claim. Empty = the claim is not in the evidence. */
	support: string[];
}

export const SENTENCES = ['s1', 's2', 's3', 's4', 's5', 's6', 's7', 's8'];

export const CLAIMS: ClaimDef[] = [
	{ id: 'c1', support: ['s3'] },
	{ id: 'c2', support: ['s5'] },
	{ id: 'c4', support: [] },
	{ id: 'c3', support: ['s6'] },
	{ id: 'c5', support: [] },
	{ id: 'c6', support: ['s4'] },
];

export type ClaimStatus = 'open' | 'grounded' | 'ungrounded';

export interface ClaimState {
	status: ClaimStatus;
	/** The sentence the learner linked (grounded claims). */
	sentence?: string;
	attempts: number;
}

export interface GroundState {
	selected: string | null;
	claims: Record<string, ClaimState>;
}

export type Feedback = 'grounded' | 'wrong' | 'ungrounded' | 'hasSupport' | 'noClaim' | 'done';

export function initial(claims = CLAIMS): GroundState {
	return { selected: null, claims: Object.fromEntries(claims.map((c) => [c.id, { status: 'open' as ClaimStatus, attempts: 0 }])) };
}

const def = (id: string, claims = CLAIMS) => claims.find((c) => c.id === id);

export function select(s: GroundState, claimId: string): GroundState {
	return s.claims[claimId] ? { ...s, selected: claimId } : s;
}

/** The learner points at a sentence as the evidence for the selected claim. */
export function link(s: GroundState, sentenceId: string, claims = CLAIMS): { state: GroundState; feedback: Feedback } {
	const id = s.selected;
	if (!id) return { state: s, feedback: 'noClaim' };
	const cur = s.claims[id];
	if (cur.status !== 'open') return { state: s, feedback: 'done' };
	const ok = def(id, claims)?.support.includes(sentenceId) ?? false;
	const next: ClaimState = ok ? { status: 'grounded', sentence: sentenceId, attempts: cur.attempts + 1 } : { ...cur, attempts: cur.attempts + 1 };
	return { state: { ...s, claims: { ...s.claims, [id]: next } }, feedback: ok ? 'grounded' : 'wrong' };
}

/** The learner says no sentence supports the selected claim. */
export function noSupport(s: GroundState, claims = CLAIMS): { state: GroundState; feedback: Feedback } {
	const id = s.selected;
	if (!id) return { state: s, feedback: 'noClaim' };
	const cur = s.claims[id];
	if (cur.status !== 'open') return { state: s, feedback: 'done' };
	const unsupported = (def(id, claims)?.support.length ?? 0) === 0;
	const next: ClaimState = unsupported ? { status: 'ungrounded', attempts: cur.attempts + 1 } : { ...cur, attempts: cur.attempts + 1 };
	return { state: { ...s, claims: { ...s.claims, [id]: next } }, feedback: unsupported ? 'ungrounded' : 'hasSupport' };
}

/** Resolve every open claim: supported ones are linked to their first sentence, the rest turn red. */
export function reveal(s: GroundState, claims = CLAIMS): GroundState {
	const out: Record<string, ClaimState> = {};
	for (const c of claims) {
		const cur = s.claims[c.id];
		if (cur.status !== 'open') out[c.id] = cur;
		else out[c.id] = c.support.length ? { status: 'grounded', sentence: c.support[0], attempts: cur.attempts } : { status: 'ungrounded', attempts: cur.attempts };
	}
	return { ...s, claims: out };
}

export function summary(s: GroundState): { g: number; u: number; o: number } {
	const v = Object.values(s.claims);
	return { g: v.filter((c) => c.status === 'grounded').length, u: v.filter((c) => c.status === 'ungrounded').length, o: v.filter((c) => c.status === 'open').length };
}

/** 1-based sentence number, as shown in the report. */
export function sentenceNumber(id: string): number {
	return SENTENCES.indexOf(id) + 1;
}
