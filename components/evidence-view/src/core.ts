// Evidence view: data contract and pure helpers (no DOM). See ../README.md for the JSON contract.

export type Lang = 'en' | 'es';
/** A display string: plain (same in every language) or one per language. */
export type Text = string | Partial<Record<Lang, string>>;

export const VERDICTS = ['supported', 'not_in_source', 'wrong_value'] as const;
export type Verdict = (typeof VERDICTS)[number];

/** quote: the text the claim cites. value: what the source actually writes (the token the verdict hinges on).
 *  context: the surrounding block (a whole time row, say), drawn as a faint band. */
export const ROLES = ['quote', 'value', 'context'] as const;
export type Role = (typeof ROLES)[number];

export interface Span {
	source: string;
	/** The line's `n`. */
	line: number;
	/** Character offsets in the line text, end exclusive. Omit both to mark the whole line. */
	start?: number;
	end?: number;
	role: Role;
}

export interface SourceLine {
	n: number;
	text: string;
}

export interface Source {
	id: string;
	label: Text;
	meta?: Text;
	/** Print the line numbers (a report cited by line). Default false. */
	numbered?: boolean;
	/** Monospace text (extracted PDF text keeps its column spacing). Default false. */
	mono?: boolean;
	/** Collapse runs of lines no claim touches (keeping one line of context) behind a "show" button. */
	fold?: boolean;
	lines: SourceLine[];
}

export interface Field {
	label: Text;
	value: string;
}

export interface Claim {
	id: string;
	/** Short heading in monospace: a time span, a clause id. */
	head?: string;
	text: Text;
	fields?: Field[];
	verdict: Verdict;
	/** The checker rejected it (shows a "Rejected" chip next to the verdict). */
	rejected?: boolean;
	reason: Text;
	/** The checker's own output, verbatim. */
	checker?: string;
	spans: Span[];
}

export interface Group {
	id: string;
	label: Text;
	note?: Text;
	claims: Claim[];
}

export interface EvidenceDoc {
	id: string;
	title?: Text;
	prompt?: { label: Text; text: Text };
	sources: Source[];
	groups: Group[];
	provenance?: { script?: string; checker?: string; credit?: string };
}

export function pick(text: Text | undefined, lang: Lang): string {
	if (text === undefined) return '';
	if (typeof text === 'string') return text;
	return text[lang] ?? text.en ?? text.es ?? '';
}

export function escapeHtml(s: string): string {
	return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

export function fill(template: string, vars: Record<string, string | number>): string {
	return template.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));
}

export function allClaims(doc: EvidenceDoc): Claim[] {
	return doc.groups.flatMap((g) => g.claims);
}

/** The document cut down to the named groups, keeping only the sources their claims cite. Throws on an unknown id. */
export function subset(doc: EvidenceDoc, groupIds: string[]): EvidenceDoc {
	const groups = doc.groups.filter((g) => groupIds.includes(g.id));
	const missing = groupIds.filter((id) => !doc.groups.some((g) => g.id === id));
	if (missing.length) throw new Error(`no group ${missing.join(', ')} in ${doc.id}`);
	const cited = new Set(groups.flatMap((g) => g.claims.flatMap((c) => c.spans.map((s) => s.source))));
	return { ...doc, id: `${doc.id}-${groupIds.join('-')}`, groups, sources: doc.sources.filter((s) => cited.has(s.id)) };
}

/** Problems with a document, as messages; empty when it is usable. */
export function validate(doc: EvidenceDoc): string[] {
	const errs: string[] = [];
	const lines = new Map<string, Map<number, string>>();
	for (const s of doc.sources ?? []) lines.set(s.id, new Map(s.lines.map((l) => [l.n, l.text])));
	const ids = new Set<string>();
	const claims = allClaims(doc);
	if (!claims.length) errs.push('no claims');
	for (const c of claims) {
		if (ids.has(c.id)) errs.push(`duplicate claim id ${c.id}`);
		ids.add(c.id);
		if (!(VERDICTS as readonly string[]).includes(c.verdict)) errs.push(`${c.id}: unknown verdict ${c.verdict}`);
		for (const sp of c.spans ?? []) {
			const text = lines.get(sp.source)?.get(sp.line);
			if (text === undefined) errs.push(`${c.id}: no line ${sp.source}:${sp.line}`);
			else if (sp.start !== undefined || sp.end !== undefined) {
				const a = sp.start ?? 0;
				const b = sp.end ?? text.length;
				if (!(a >= 0 && a < b && b <= text.length)) errs.push(`${c.id}: span ${a}-${b} outside ${sp.source}:${sp.line}`);
			}
			if (!(ROLES as readonly string[]).includes(sp.role)) errs.push(`${c.id}: unknown role ${sp.role}`);
		}
	}
	return errs;
}

export interface Segment {
	text: string;
	/** Inline roles covering this piece, in ROLES order. */
	roles: Role[];
}

/** Cut a line into pieces at every span boundary; each piece lists the inline roles that cover it.
 *  Whole-line spans (no offsets) are not inline: see lineRoles. */
export function segmentLine(text: string, spans: Span[]): Segment[] {
	const inline = spans.filter((s) => s.start !== undefined || s.end !== undefined);
	const cuts = new Set<number>([0, text.length]);
	for (const s of inline) {
		cuts.add(Math.max(0, Math.min(text.length, s.start ?? 0)));
		cuts.add(Math.max(0, Math.min(text.length, s.end ?? text.length)));
	}
	const pts = [...cuts].sort((a, b) => a - b);
	const out: Segment[] = [];
	for (let i = 0; i + 1 < pts.length; i++) {
		const [a, b] = [pts[i], pts[i + 1]];
		if (a === b) continue;
		const roles = ROLES.filter((r) => inline.some((s) => s.role === r && (s.start ?? 0) <= a && b <= (s.end ?? text.length)));
		const prev = out[out.length - 1];
		if (prev && prev.roles.join() === roles.join()) prev.text += text.slice(a, b);
		else out.push({ text: text.slice(a, b), roles });
	}
	if (!out.length) out.push({ text, roles: [] });
	return out;
}

/** Roles a claim gives a whole line: whole-line spans, plus "cited" when any inline span sits on it. */
export function lineRoles(spans: Span[]): (Role | 'cited')[] {
	const out: (Role | 'cited')[] = ROLES.filter((r) => spans.some((s) => s.role === r && s.start === undefined && s.end === undefined));
	if (spans.some((s) => s.start !== undefined || s.end !== undefined)) out.push('cited');
	return out;
}

/** The claim's spans on one line. */
export function spansOn(claim: Claim | undefined, source: string, line: number): Span[] {
	return (claim?.spans ?? []).filter((s) => s.source === source && s.line === line);
}

export type Piece = { kind: 'line'; line: SourceLine } | { kind: 'fold'; lines: SourceLine[] };

/** Lines of a source as shown: with `fold`, runs of lines that no claim touches (and that are more than
 *  `margin` lines from a touched one) become one fold. A run shorter than 3 lines is never folded. */
export function foldSource(src: Source, claims: Claim[], margin = 1): Piece[] {
	if (!src.fold) return src.lines.map((line) => ({ kind: 'line', line }));
	const touched = src.lines.map((l) => claims.some((c) => c.spans.some((s) => s.source === src.id && s.line === l.n)));
	const keep = src.lines.map((_, i) => touched.slice(Math.max(0, i - margin), i + margin + 1).some(Boolean));
	const out: Piece[] = [];
	let run: SourceLine[] = [];
	const flush = () => {
		if (run.length >= 3) out.push({ kind: 'fold', lines: run });
		else for (const line of run) out.push({ kind: 'line', line });
		run = [];
	};
	src.lines.forEach((line, i) => {
		if (keep[i]) {
			flush();
			out.push({ kind: 'line', line });
		} else run.push(line);
	});
	flush();
	return out;
}

/** How many claims carry each verdict, and how many were rejected. */
export function tally(claims: Claim[]): Record<Verdict, number> & { rejected: number } {
	const out = { supported: 0, not_in_source: 0, wrong_value: 0, rejected: 0 };
	for (const c of claims) {
		out[c.verdict] += 1;
		if (c.rejected) out.rejected += 1;
	}
	return out;
}

/** Where a claim rests, for the status line: "l.76" for numbered sources, the source label otherwise. */
export function whereOf(doc: EvidenceDoc, claim: Claim, lang: Lang, lineWord = 'l.'): string {
	const parts: string[] = [];
	// what it cites (quote spans); a claim without a quote rests on whatever it marks
	const hasQuote = claim.spans.some((s) => s.role === 'quote');
	for (const src of doc.sources) {
		const own = claim.spans.filter((s) => s.source === src.id && (hasQuote ? s.role === 'quote' : s.role !== 'context'));
		if (!own.length) continue;
		if (src.numbered) {
			const ns = [...new Set(own.map((s) => s.line))].sort((a, b) => a - b);
			parts.push(ns.map((n) => `${lineWord}${n}`).join(', '));
		} else parts.push(pick(src.label, lang).split(' · ')[0]);
	}
	return parts.join(' + ');
}

/** Next claim index for a key, or null when the key does not move the selection. */
export function step(key: string, index: number, count: number): number | null {
	if (key === 'ArrowDown' || key === 'ArrowRight') return Math.min(count - 1, index + 1);
	if (key === 'ArrowUp' || key === 'ArrowLeft') return Math.max(0, index - 1);
	if (key === 'Home') return 0;
	if (key === 'End') return count - 1;
	return null;
}
