// Course structure (PROGRAM.md §0 and module tables). Strings live in /i18n/*.json.
import es from '../../../i18n/es.json';
import en from '../../../i18n/en.json';

export type Lang = 'es' | 'en';
export type Strings = typeof es;

const STRINGS: Record<Lang, Strings> = { es, en };

export function t(lang: Lang): Strings {
	return STRINGS[lang];
}

export type Feature = 'perforations' | 'tubing' | 'wireline' | 'plugs';

export interface ModuleDef {
	id: number;
	slug: string;
	labs: string[];
	/** Section top and shoe depth (m MD). Schematic only, not to scale. */
	top: number;
	bottom: number;
	/** Bit size, inches (display only). */
	hole: string;
	/** Run as a liner hung off the previous string, or full to surface, or left as open hole. */
	string: 'casing' | 'liner' | 'open';
	features: Feature[];
}

export const MODULES: ModuleDef[] = [
	{ id: 0, slug: 'm0', labs: ['0.1', '0.2'], top: 0, bottom: 30, hole: '36', string: 'casing', features: [] },
	{ id: 1, slug: 'm1', labs: ['1.1', '1.2'], top: 30, bottom: 450, hole: '26', string: 'casing', features: [] },
	{ id: 2, slug: 'm2', labs: ['2.1', '2.2'], top: 450, bottom: 1200, hole: '17½', string: 'casing', features: [] },
	{ id: 3, slug: 'm3', labs: ['3.1', '3.2', '3.3'], top: 1200, bottom: 2400, hole: '12¼', string: 'casing', features: [] },
	{ id: 4, slug: 'm4', labs: ['4.1', '4.2', '4.3'], top: 2400, bottom: 3000, hole: '8½', string: 'liner', features: ['perforations'] },
	{ id: 5, slug: 'm5', labs: ['5.1', '5.2', '5.3'], top: 3000, bottom: 3500, hole: '6', string: 'liner', features: ['tubing', 'perforations'] },
	{ id: 6, slug: 'm6', labs: ['6.1', '6.2', '6.3'], top: 3500, bottom: 3900, hole: '4¾', string: 'liner', features: ['wireline'] },
	{ id: 7, slug: 'm7', labs: ['7.1', '7.2'], top: 3900, bottom: 4200, hole: '3⅞', string: 'open', features: ['plugs'] },
];

export const TAGS = ['CODE', 'ENG', 'STAT', 'AI'] as const;

/** Locale-aware link inside the site. English is the root locale; Spanish lives under /es/. */
export function href(lang: Lang, path: string): string {
	const base = import.meta.env.BASE_URL.replace(/\/$/, '');
	const clean = path.replace(/^\//, '');
	return `${base}${lang === 'es' ? '/es' : ''}/${clean}`;
}

export function labSlug(labId: string): string {
	return labId.replace('.', '-');
}

export function plural(forms: { one: string; other: string }, n: number): string {
	return (n === 1 ? forms.one : forms.other).replace('{n}', String(n));
}
