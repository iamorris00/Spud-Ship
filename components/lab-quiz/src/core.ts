// Pure, DOM-free logic for lab quizzes (step 9) and oilfield checklists (step 5): contract checks,
// localisation, scoring and checklist state that survives a missing or broken localStorage.
// Schemas: labs/README.md (quiz.yaml, checklist.yaml).

export type Lang = 'es' | 'en';
export interface Bilingual {
	es: string;
	en: string;
}

export const TAGS = ['CODE', 'ENG', 'STAT', 'AI'] as const;
export type Tag = (typeof TAGS)[number];

/** One entry of quiz.yaml. `answer` is a 0-based index into `options`. */
export interface QuizItemSource {
	id: string;
	q: Bilingual;
	options: Bilingual[];
	answer: number;
	why: Bilingual;
}

/** A quiz item in one language, as the renderer uses it. */
export interface QuizItem {
	id: string;
	q: string;
	options: string[];
	answer: number;
	why: string;
}

export interface ChecklistItem {
	/** Stable id within the lab: `<TAG>-<index>`. */
	id: string;
	text: string;
}

export interface ChecklistGroup {
	tag: Tag;
	items: ChecklistItem[];
}

const isText = (v: unknown): v is string => typeof v === 'string' && v.trim() !== '';
const isBilingual = (v: unknown): v is Bilingual => !!v && typeof v === 'object' && isText((v as Bilingual).es) && isText((v as Bilingual).en);

/** Check a parsed quiz.yaml and pick one language. Throws with a precise message (shown as a build error). */
export function localizeQuiz(raw: unknown, lang: Lang, source = 'quiz.yaml'): QuizItem[] {
	if (!Array.isArray(raw) || raw.length === 0) throw new Error(`${source}: expected a non-empty list of questions`);
	const ids = new Set<string>();
	return raw.map((item: QuizItemSource, k) => {
		const where = `${source}: question ${k + 1}${isText(item?.id) ? ` (${item.id})` : ''}`;
		if (!isText(item?.id)) throw new Error(`${where}: missing id`);
		if (ids.has(item.id)) throw new Error(`${where}: duplicate id`);
		ids.add(item.id);
		if (!isBilingual(item.q)) throw new Error(`${where}: q needs es and en`);
		if (!Array.isArray(item.options) || item.options.length < 2 || !item.options.every(isBilingual)) throw new Error(`${where}: options needs at least two {es, en} entries`);
		if (!Number.isInteger(item.answer) || item.answer < 0 || item.answer >= item.options.length) throw new Error(`${where}: answer must be a 0-based index into options`);
		if (!isBilingual(item.why)) throw new Error(`${where}: why needs es and en`);
		return { id: item.id, q: item.q[lang], options: item.options.map((o) => o[lang]), answer: item.answer, why: item.why[lang] };
	});
}

/** Check a parsed checklist.yaml (four keys CODE, ENG, STAT, AI) and pick one language. */
export function localizeChecklist(raw: unknown, lang: Lang, source = 'checklist.yaml'): ChecklistGroup[] {
	if (!raw || typeof raw !== 'object' || Array.isArray(raw)) throw new Error(`${source}: expected the keys ${TAGS.join(', ')}`);
	const obj = raw as Record<string, unknown>;
	const extra = Object.keys(obj).filter((k) => !(TAGS as readonly string[]).includes(k));
	if (extra.length) throw new Error(`${source}: unknown key(s) ${extra.join(', ')}; allowed: ${TAGS.join(', ')}`);
	return TAGS.map((tag) => {
		const list = obj[tag];
		if (!Array.isArray(list) || list.length === 0) throw new Error(`${source}: ${tag} needs at least one {es, en} question`);
		return {
			tag,
			items: list.map((q, i) => {
				if (!isBilingual(q)) throw new Error(`${source}: ${tag} item ${i + 1} needs es and en`);
				return { id: `${tag}-${i}`, text: q[lang] };
			}),
		};
	});
}

export interface QuizScore {
	correct: number;
	answered: number;
	total: number;
	/** Every question answered. */
	done: boolean;
}

/** Score a set of answers (index per question, null/undefined = not answered yet). */
export function scoreQuiz(items: ReadonlyArray<Pick<QuizItem, 'answer' | 'options'>>, answers: ReadonlyArray<number | null | undefined>): QuizScore {
	let correct = 0;
	let answered = 0;
	items.forEach((item, k) => {
		const a = answers[k];
		if (!Number.isInteger(a) || (a as number) < 0 || (a as number) >= item.options.length) return;
		answered++;
		if (a === item.answer) correct++;
	});
	return { correct, answered, total: items.length, done: items.length > 0 && answered === items.length };
}

/** Fill {name} placeholders in a UI string. */
export function fill(template: string, vars: Record<string, string | number>): string {
	return template.replace(/\{(\w+)\}/g, (m, k: string) => (k in vars ? String(vars[k]) : m));
}

// ---- checklist state ------------------------------------------------------------

/** The part of the Web Storage API the checklist needs (localStorage, or a stand-in in tests). */
export interface KeyValueStore {
	getItem(key: string): string | null;
	setItem(key: string, value: string): void;
	removeItem(key: string): void;
}

/**
 * Get a store without letting it break the page. Reading `window.localStorage` can itself throw
 * (blocked cookies, sandboxed iframes, some private modes), and a store can refuse writes (quota).
 * Returns null when it cannot be used.
 */
export function safeStorage(get: () => KeyValueStore | null | undefined): KeyValueStore | null {
	try {
		const store = get();
		if (!store) return null;
		const probe = '__spud-ship-probe__';
		store.setItem(probe, '1');
		store.removeItem(probe);
		return store;
	} catch {
		return null;
	}
}

export const checklistKey = (lab: string) => `spud-ship:checklist:${lab}`;

export interface ChecklistState {
	readonly checked: ReadonlySet<string>;
	/** True while ticks are being written to storage; false when only kept in memory. */
	readonly persisted: boolean;
	set(id: string, on: boolean): void;
	clear(): void;
}

/** Ticks for one lab: loaded from the store if it works, always kept in memory, saved on every change. */
export function createChecklistState(lab: string, ids: ReadonlyArray<string>, store: KeyValueStore | null): ChecklistState {
	const known = new Set(ids);
	const checked = new Set<string>();
	const key = checklistKey(lab);
	let persisted = !!store;
	if (store) {
		try {
			const saved = JSON.parse(store.getItem(key) ?? 'null');
			if (saved && Array.isArray(saved.checked)) for (const id of saved.checked) if (known.has(id)) checked.add(id);
		} catch {
			// unreadable or corrupt entry: start empty, keep going
		}
	}
	const save = () => {
		if (!store || !persisted) return;
		try {
			if (checked.size) store.setItem(key, JSON.stringify({ v: 1, checked: [...checked] }));
			else store.removeItem(key);
		} catch {
			persisted = false;
		}
	};
	return {
		checked,
		get persisted() {
			return persisted;
		},
		set(id, on) {
			if (!known.has(id)) return;
			if (on) checked.add(id);
			else checked.delete(id);
			save();
		},
		clear() {
			checked.clear();
			save();
		},
	};
}
