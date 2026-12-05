// Pure logic for "embeddings and retrieval": the same tokenizer and TF-IDF as site/scripts/ai_retrieval_map.py,
// cosine similarity on the full vectors, and the 2-D PCA projection of a typed question. Not a neural embedding.
import type { Lang } from '../../shared/util.ts';

export interface ChunkPoint {
	id: string;
	jurisdiction: string;
	x: number;
	y: number;
	/** Sparse L2-normalized TF-IDF vector: [term index, weight]. */
	v: [number, number][];
}

export interface RetrievalModel {
	schema: number;
	lang: Lang;
	method: string;
	home: string;
	top_k: number;
	vocab: string[];
	idf: number[];
	mean: number[];
	components: [number[], number[]];
	chunks: ChunkPoint[];
	questions: string[];
}

// Must match STOPWORDS in site/scripts/ai_retrieval_map.py (the test checks the vectors agree).
const STOP: Record<Lang, Set<string>> = {
	en: new Set(
		'a an the and or of to in on at by for with from as is are be been was were it its this that these those any each every all shall must may can do does did i my me how what when where which who whom if so not no than then there their they them we you your more less both only own other such into out up has have had will would should could'.split(
			' ',
		),
	),
	es: new Set(
		'el la los las un una unos unas de del al a en y e o u que por para con sin se su sus es son ser fue sea debe deben debera puede pueden como cuando donde cual cuales quien este esta estos estas ese esa esos esas lo le les mi mis tu tus si no ni mas muy todo toda todos todas cada cualquier otro otra otros otras ya hay ha han solo yo me nos'.split(
			' ',
		),
	),
};

export function fold(text: string): string {
	return text.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
}

export function stem(word: string, lang: Lang): string {
	if (lang === 'es') {
		if (word.length > 5 && word.endsWith('es')) return word.slice(0, -2);
		if (word.length > 4 && word.endsWith('s')) return word.slice(0, -1);
		return word;
	}
	if (word.length > 3 && word.endsWith('s') && !word.endsWith('ss')) return word.slice(0, -1);
	return word;
}

export function tokenize(text: string, lang: Lang): string[] {
	const out: string[] = [];
	for (const w of fold(text).match(/[a-z0-9]+/g) ?? []) {
		if (STOP[lang].has(w)) continue;
		const digits = /^[0-9]+$/.test(w);
		if (!digits && w.length < 3) continue;
		out.push(digits ? w : stem(w, lang));
	}
	return out;
}

export type Sparse = Map<number, number>;

/** TF-IDF vector of a text in the model's vocabulary, scaled to length 1. Unknown words are ignored. */
export function vectorize(text: string, m: RetrievalModel): Sparse {
	const index = vocabIndex(m);
	const v: Sparse = new Map();
	for (const t of tokenize(text, m.lang)) {
		const k = index.get(t);
		if (k !== undefined) v.set(k, (v.get(k) ?? 0) + 1);
	}
	let norm = 0;
	for (const [k, c] of v) {
		const w = c * m.idf[k];
		v.set(k, w);
		norm += w * w;
	}
	norm = Math.sqrt(norm);
	if (norm) for (const [k, w] of v) v.set(k, w / norm);
	return v;
}

const indexCache = new WeakMap<RetrievalModel, Map<string, number>>();
function vocabIndex(m: RetrievalModel): Map<string, number> {
	let idx = indexCache.get(m);
	if (!idx) {
		idx = new Map(m.vocab.map((t, i) => [t, i]));
		indexCache.set(m, idx);
	}
	return idx;
}

export function cosine(a: Sparse, b: [number, number][]): number {
	let s = 0;
	for (const [k, w] of b) s += (a.get(k) ?? 0) * w;
	return s;
}

/** Position of a vector on the 2-D map: (v - mean) projected on the two PCA directions. */
export function project(v: Sparse, m: RetrievalModel): [number, number] {
	const out: [number, number] = [0, 0];
	for (let r = 0; r < 2; r++) {
		const c = m.components[r];
		let s = 0;
		for (let k = 0; k < c.length; k++) s += ((v.get(k) ?? 0) - m.mean[k]) * c[k];
		out[r] = s;
	}
	return out;
}

export interface Hit {
	id: string;
	jurisdiction: string;
	sim: number;
}

export interface SearchResult {
	hits: Hit[];
	/** The question had no word the chunks use. */
	empty: boolean;
	point: [number, number];
}

/** Top-k chunks by cosine similarity (stable on ties); optionally only one jurisdiction. */
export function search(m: RetrievalModel, text: string, opts: { k?: number; only?: string } = {}): SearchResult {
	const q = vectorize(text, m);
	const k = opts.k ?? m.top_k;
	const point = project(q, m);
	if (!q.size) return { hits: [], empty: true, point };
	const hits = m.chunks
		.filter((c) => !opts.only || c.jurisdiction === opts.only)
		.map((c, i) => ({ id: c.id, jurisdiction: c.jurisdiction, sim: cosine(q, c.v), i }))
		.filter((h) => h.sim > 0)
		.sort((a, b) => b.sim - a.sim || a.i - b.i)
		.slice(0, k)
		.map(({ id, jurisdiction, sim }) => ({ id, jurisdiction, sim }));
	return { hits, empty: hits.length === 0, point };
}

export function validateModel(d: unknown): d is RetrievalModel {
	const x = d as RetrievalModel;
	if (!x || !Array.isArray(x.vocab) || !Array.isArray(x.chunks) || !x.chunks.length) return false;
	const V = x.vocab.length;
	return (
		x.idf?.length === V &&
		x.mean?.length === V &&
		x.components?.length === 2 &&
		x.components.every((c) => c.length === V) &&
		x.chunks.every((c) => typeof c.x === 'number' && typeof c.y === 'number' && c.v.every(([k]) => k >= 0 && k < V)) &&
		typeof x.home === 'string'
	);
}
