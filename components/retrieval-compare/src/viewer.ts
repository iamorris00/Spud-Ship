// DOM layer of the retrieval comparison: query picker, language and filter switches, one ranked list per
// retriever side by side (rank, clause id, country, score; the right clause highlighted) and the hit@k table.
import {
	type Lang,
	type QueryEntry,
	type RetrievalCompareJson,
	LANGS,
	fill,
	firstHitRank,
	formatScore,
	hitTable,
	isRight,
	validateRetrievalCompare,
} from './core.ts';

export interface RetrievalCompareLabels {
	query: string;
	language: string;
	languageNames: Record<Lang, string>;
	filter: string;
	expected: string;
	translatedNote: string;
	rank: string;
	clause: string;
	country: string;
	score: string;
	/** Names, one line of "what the score means", per retriever id. */
	retrievers: Record<string, string>;
	scoreMeaning: Record<string, string>;
	right: string;
	wrongCountry: string;
	notFound: string;
	/** {rank} */
	foundAt: string;
	hitTitle: string;
	hit3: string;
	hit5: string;
	all: string;
	/** {n} */
	questions: string;
	invalid: string;
	/** {codes} */
	invalidDetail: string;
	/** {query} {lang} */
	ariaLabel: string;
}

export interface RetrievalCompareOptions {
	labels?: Partial<RetrievalCompareLabels>;
	/** State on load: a query id, a language, and whether the jurisdiction filter is on. */
	initial?: { query?: string; lang?: Lang; filter?: boolean };
	/** Order of the countries in the table and the picker. */
	jurisdictions?: string[];
}

export interface RetrievalCompareHandle {
	set(state: { query?: string; lang?: Lang; filter?: boolean }): void;
	destroy(): void;
}

const DEFAULT_LABELS: RetrievalCompareLabels = {
	query: 'Question',
	language: 'Question language',
	languageNames: { en: 'English', es: 'Spanish' },
	filter: 'Restrict to the jurisdiction named in the question',
	expected: 'Right clause',
	translatedNote: 'Translated for this page',
	rank: 'Rank',
	clause: 'Clause',
	country: 'Country',
	score: 'Score',
	retrievers: { bm25: 'BM25', dense: 'Dense', hybrid: 'Hybrid', rerank: 'Dense + rerank' },
	scoreMeaning: { bm25: 'BM25 score', dense: 'cosine', hybrid: 'rank-fusion score', rerank: 'reranker score' },
	right: 'right clause',
	wrongCountry: 'wrong country',
	notFound: 'right clause not in the top 5',
	foundAt: 'right clause at rank {rank}',
	hitTitle: 'Questions answered (hit@k) by country',
	hit3: 'hit@3',
	hit5: 'hit@5',
	all: 'All',
	questions: '{n} questions',
	invalid: 'This data cannot be shown.',
	invalidDetail: 'This data cannot be shown ({codes}).',
	ariaLabel: 'Ranked results of four retrievers for question {query} in {lang}.',
};

const JURISDICTIONS = ['US', 'NO', 'CO'];

function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string): HTMLElementTagNameMap[K] {
	const e = document.createElement(tag);
	if (cls) e.className = cls;
	if (text !== undefined) e.textContent = text;
	return e;
}

let uid = 0;

export function createRetrievalCompare(host: HTMLElement, data: RetrievalCompareJson, options: RetrievalCompareOptions = {}): RetrievalCompareHandle {
	const L: RetrievalCompareLabels = { ...DEFAULT_LABELS, ...options.labels };
	host.textContent = '';
	const codes = validateRetrievalCompare(data);
	const root = el('div', 'rc');
	host.append(root);
	if (codes.length) {
		root.append(el('p', 'rc-error', fill(L.invalidDetail, { codes: codes.slice(0, 4).join(', ') })));
		return { set() {}, destroy: () => root.remove() };
	}
	const juris = options.jurisdictions ?? JURISDICTIONS;
	const id = `rc${++uid}`;
	const state = {
		query: options.initial?.query && data.queries.some((q) => q.id === options.initial?.query) ? options.initial.query : data.queries[0].id,
		lang: (options.initial?.lang ?? 'en') as Lang,
		filter: options.initial?.filter ?? false,
	};

	// controls
	const controls = el('div', 'rc-controls');
	const qWrap = el('div', 'rc-field');
	const qLabel = el('label', 'rc-label', L.query);
	qLabel.htmlFor = `${id}-q`;
	const select = el('select', 'rc-select');
	select.id = `${id}-q`;
	for (const j of juris) {
		const group = el('optgroup');
		group.label = j;
		for (const q of data.queries.filter((x) => x.jurisdiction === j)) {
			const o = el('option', undefined, `${q.id} · ${q.en.length > 70 ? `${q.en.slice(0, 68)}…` : q.en}`);
			o.value = q.id;
			group.append(o);
		}
		select.append(group);
	}
	qWrap.append(qLabel, select);

	const langWrap = el('fieldset', 'rc-field rc-lang');
	langWrap.append(el('legend', 'rc-label', L.language));
	const langBtns = new Map<Lang, HTMLInputElement>();
	for (const lang of LANGS) {
		const lab = el('label', 'rc-radio');
		const inp = el('input');
		inp.type = 'radio';
		inp.name = `${id}-lang`;
		inp.value = lang;
		langBtns.set(lang, inp);
		lab.append(inp, el('span', undefined, L.languageNames[lang]));
		langWrap.append(lab);
	}

	const filtWrap = el('label', 'rc-check');
	const filt = el('input');
	filt.type = 'checkbox';
	filtWrap.append(filt, el('span', undefined, L.filter));
	controls.append(qWrap, langWrap, filtWrap);

	const question = el('p', 'rc-question');
	const meta = el('p', 'rc-meta');
	const grid = el('div', 'rc-grid');
	grid.setAttribute('role', 'group');
	const tableWrap = el('div', 'rc-hit');
	root.append(controls, question, meta, grid, tableWrap);

	function render() {
		const q = data.queries.find((x) => x.id === state.query) as QueryEntry;
		select.value = state.query;
		langBtns.forEach((inp, lang) => (inp.checked = lang === state.lang));
		filt.checked = state.filter;
		grid.setAttribute('aria-label', fill(L.ariaLabel, { query: q.id, lang: L.languageNames[state.lang] }));

		question.textContent = q[state.lang];
		meta.textContent = '';
		meta.append(el('span', 'rc-meta-key', `${L.expected}: `), el('code', undefined, q.expected.join(' · ')));
		if (q.translated?.[state.lang]) meta.append(el('span', 'rc-meta-note', ` · ${L.translatedNote}`));

		grid.textContent = '';
		for (const r of data.retrievers) {
			const rows = q.results[state.lang][state.filter ? 'on' : 'off'][r] ?? [];
			const rank = firstHitRank(rows, q);
			const card = el('section', 'rc-card');
			const head = el('h4', 'rc-card-title', L.retrievers[r] ?? r);
			const verdict = el('p', `rc-verdict ${rank === null ? 'rc-miss' : 'rc-found'}`, rank === null ? L.notFound : fill(L.foundAt, { rank }));
			const table = el('table', 'rc-table');
			const cap = el('caption', 'rc-sr', `${L.retrievers[r] ?? r}`);
			const thead = el('thead');
			const hr = el('tr');
			for (const h of [L.rank, L.clause, L.country, `${L.score} (${L.scoreMeaning[r] ?? ''})`]) hr.append(el('th', undefined, h));
			thead.append(hr);
			const tbody = el('tbody');
			rows.forEach((row, i) => {
				const right = isRight(row, q);
				const wrong = row[2] !== q.jurisdiction;
				const tr = el('tr', right ? 'rc-row rc-right' : 'rc-row');
				const clause = el('td', 'rc-clause', row[0]);
				if (right) clause.append(el('span', 'rc-tag rc-tag-right', ` ✓ ${L.right}`));
				const country = el('td', wrong ? 'rc-country rc-wrong' : 'rc-country', row[2]);
				if (wrong) country.append(el('span', 'rc-tag', ` ≠ ${L.wrongCountry}`));
				tr.append(el('td', 'rc-num', String(i + 1)), clause, country, el('td', 'rc-num', formatScore(row[3])));
				tbody.append(tr);
			});
			table.append(cap, thead, tbody);
			card.append(head, verdict, table);
			grid.append(card);
		}

		// hit table
		tableWrap.textContent = '';
		const rowsData = hitTable(data, state.lang, state.filter, juris);
		const t = el('table', 'rc-table rc-hit-table');
		t.append(el('caption', 'rc-caption', `${L.hitTitle} · ${L.languageNames[state.lang]}`));
		const th = el('thead');
		const r1 = el('tr');
		r1.append(el('th'));
		for (const j of juris) {
			const c = rowsData[0].cells[j];
			const h = el('th', undefined, `${j} (${fill(L.questions, { n: c?.n ?? 0 })})`);
			h.colSpan = 2;
			r1.append(h);
		}
		const hAll = el('th', undefined, `${L.all} (${fill(L.questions, { n: rowsData[0].total.n })})`);
		hAll.colSpan = 2;
		r1.append(hAll);
		const r2 = el('tr');
		r2.append(el('th'));
		for (let i = 0; i <= juris.length; i++) r2.append(el('th', 'rc-sub', L.hit3), el('th', 'rc-sub', L.hit5));
		th.append(r1, r2);
		const tb = el('tbody');
		for (const row of rowsData) {
			const tr = el('tr');
			tr.append(el('th', 'rc-rowhead', L.retrievers[row.retriever] ?? row.retriever));
			for (const c of [...juris.map((j) => row.cells[j]), row.total]) {
				tr.append(el('td', 'rc-num', `${c.hit3}/${c.n}`), el('td', 'rc-num', `${c.hit5}/${c.n}`));
			}
			tb.append(tr);
		}
		t.append(th, tb);
		const scroll = el('div', 'rc-scroll');
		scroll.append(t);
		tableWrap.append(scroll);
	}

	select.addEventListener('change', () => {
		state.query = select.value;
		render();
	});
	for (const [lang, inp] of langBtns) {
		inp.addEventListener('change', () => {
			if (inp.checked) {
				state.lang = lang;
				render();
			}
		});
	}
	filt.addEventListener('change', () => {
		state.filter = filt.checked;
		render();
	});
	render();

	return {
		set(s) {
			if (s.query && data.queries.some((q) => q.id === s.query)) state.query = s.query;
			if (s.lang) state.lang = s.lang;
			if (s.filter !== undefined) state.filter = s.filter;
			render();
		},
		destroy: () => root.remove(),
	};
}
