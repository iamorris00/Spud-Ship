// Small helpers shared by the "How the AI works" explainers. DOM-free parts run in Node tests too.

export type Lang = 'en' | 'es';

/** Replace {name} placeholders. Unknown placeholders are left as they are. */
export function fill(template: string, values: Record<string, string | number>): string {
	return template.replace(/\{(\w+)\}/g, (m, k: string) => (k in values ? String(values[k]) : m));
}

/** Locale number format (en: 16,000 · es: 16.000). */
export function num(v: number, lang: Lang, digits = 0): string {
	return new Intl.NumberFormat(lang === 'es' ? 'es' : 'en', { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(v);
}

export function pct(v: number, lang: Lang, digits = 0): string {
	return `${num(v * 100, lang, digits)}%`;
}

/** Seeded generator (mulberry32): same sequence on every load and in tests. */
export function rng(seed: number): () => number {
	let a = seed >>> 0;
	return () => {
		a = (a + 0x6d2b79f5) >>> 0;
		let t = a;
		t = Math.imul(t ^ (t >>> 15), t | 1);
		t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
}

// ---- DOM (browser only) ----------------------------------------------------------------------

const NS = 'http://www.w3.org/2000/svg';

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string): HTMLElementTagNameMap[K] {
	const e = document.createElement(tag);
	if (cls) e.className = cls;
	if (text !== undefined) e.textContent = text;
	return e;
}

export function svg<K extends keyof SVGElementTagNameMap>(tag: K, attrs: Record<string, string | number> = {}): SVGElementTagNameMap[K] {
	const e = document.createElementNS(NS, tag);
	for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, String(v));
	return e;
}

export function button(cls: string, text: string): HTMLButtonElement {
	const b = el('button', cls, text);
	b.type = 'button';
	return b;
}

let uid = 0;
/** Unique DOM id for label/control pairs. */
export function nextId(prefix: string): string {
	uid += 1;
	return `${prefix}-${uid}`;
}

export function reducedMotion(): boolean {
	return typeof window !== 'undefined' && !!window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/** Visually hidden polite live region. */
export function liveRegion(): HTMLParagraphElement {
	const p = el('p', 'aix-sr');
	p.setAttribute('aria-live', 'polite');
	return p;
}
