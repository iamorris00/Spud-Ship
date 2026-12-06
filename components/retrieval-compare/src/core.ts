// Pure helpers of the retrieval comparison: the data contract, validation, and the numbers the table shows.
// Everything is precomputed by site/scripts/frontier_regs.py; nothing here runs a model.

export type Lang = 'en' | 'es';
export type Row = [chunkId: string, clauseId: string, jurisdiction: string, score: number];
export type ResultSet = Record<string, Row[]>;

export interface QueryEntry {
	id: string;
	jurisdiction: string;
	/** Clause ids that answer the question. */
	expected: string[];
	en: string;
	es: string;
	/** Whether that language's wording was translated for the page (the other is the golden file's own). */
	translated?: Partial<Record<Lang, boolean>>;
	/** results[lang][filter][retriever]; filter is "off" (all jurisdictions compete) or "on". */
	results: Record<Lang, Record<'off' | 'on', ResultSet>>;
}

export interface HitCell {
	n: number;
	hit3: number;
	hit5: number;
	top1_wrong_country?: number;
}

export interface RetrievalCompareJson {
	retrievers: string[];
	queries: QueryEntry[];
	hit: Record<Lang, Record<'off' | 'on', Record<string, Record<string, HitCell>>>>;
}

export const LANGS: Lang[] = ['en', 'es'];

export function validateRetrievalCompare(d: RetrievalCompareJson): string[] {
	const codes: string[] = [];
	if (!d || !Array.isArray(d.retrievers) || d.retrievers.length === 0) return ['retrievers'];
	if (!Array.isArray(d.queries) || d.queries.length === 0) return ['queries'];
	for (const q of d.queries) {
		if (!q.id || !q.expected?.length || typeof q.en !== 'string' || typeof q.es !== 'string') codes.push(`query:${q.id}`);
		for (const lang of LANGS) {
			for (const f of ['off', 'on'] as const) {
				for (const r of d.retrievers) {
					const rows = q.results?.[lang]?.[f]?.[r];
					if (!Array.isArray(rows) || rows.some((x) => x.length !== 4)) codes.push(`results:${q.id}:${lang}:${f}:${r}`);
				}
			}
		}
	}
	if (!d.hit?.en?.off || !d.hit?.es?.off) codes.push('hit');
	return codes;
}

export function rowsFor(d: RetrievalCompareJson, queryId: string, lang: Lang, filter: boolean, retriever: string): Row[] {
	const q = d.queries.find((x) => x.id === queryId);
	return q?.results[lang][filter ? 'on' : 'off'][retriever] ?? [];
}

/** A row is right when its clause is one of the question's expected clauses. */
export function isRight(row: Row, q: QueryEntry): boolean {
	return q.expected.includes(row[1]);
}

/** The first rank (1-based) at which an expected clause appears, or null when none of the rows has one. */
export function firstHitRank(rows: Row[], q: QueryEntry): number | null {
	const i = rows.findIndex((r) => isRight(r, q));
	return i < 0 ? null : i + 1;
}

export interface HitTableRow {
	retriever: string;
	cells: Record<string, HitCell>;
	total: HitCell;
}

/** hit@3 and hit@5 per jurisdiction for each retriever, with a total. Jurisdictions come out in the given order. */
export function hitTable(d: RetrievalCompareJson, lang: Lang, filter: boolean, jurisdictions: string[]): HitTableRow[] {
	const block = d.hit[lang][filter ? 'on' : 'off'];
	return d.retrievers.map((retriever) => {
		const cells: Record<string, HitCell> = {};
		const total: HitCell = { n: 0, hit3: 0, hit5: 0, top1_wrong_country: 0 };
		for (const j of jurisdictions) {
			const c = block[retriever]?.[j] ?? { n: 0, hit3: 0, hit5: 0, top1_wrong_country: 0 };
			cells[j] = c;
			total.n += c.n;
			total.hit3 += c.hit3;
			total.hit5 += c.hit5;
			total.top1_wrong_country = (total.top1_wrong_country ?? 0) + (c.top1_wrong_country ?? 0);
		}
		return { retriever, cells, total };
	});
}

/** Score as printed: 3 decimals for cosine-sized numbers, 2 for larger ones. */
export function formatScore(s: number): string {
	return Math.abs(s) < 1 ? s.toFixed(3) : s.toFixed(2);
}

export function fill(template: string, vars: Record<string, string | number>): string {
	return template.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));
}
