// Build-time list of lab critiques: every labs/<lab>/critique.json (contract in labs/README.md).
// Shared by the gallery pages, the per-lab critique pages and the CritiqueViewer wrapper.
// The leading underscore keeps this folder out of Astro's routes.
import { type Critique, labSlug } from '../../../../components/critique-viewer/src/core.ts';
import { href, t, type Lang } from '../../data/course';

const files = import.meta.glob<Critique>('../../../../labs/*/critique.json', { eager: true, import: 'default' });
// Extras: critiques kept in the gallery without a lab folder (e.g. a lab that was replaced).
// critiques/extras/<id>.json, same contract plus `extra: {label, about}`; `lab` is the URL slug.
const extraFiles = import.meta.glob<ExtraCritique>('../../../../critiques/extras/*.json', { eager: true, import: 'default' });

type Bilingual = Record<Lang, string>;
export type ExtraCritique = Critique & { extra: { label: Bilingual; about: Bilingual } };

export interface CritiqueEntry {
	/** Folder under labs/, e.g. 0.1-first-tool (for an extra, its file name without .json) */
	folder: string;
	/** Lab id, e.g. 0.1 (for an extra, its `lab` slug, e.g. leak-classifier) */
	id: string;
	/** URL slug, e.g. 0-1 */
	slug: string;
	critique: Critique;
	/** Set for extras: the card label and a one-line description, in both languages. */
	extra?: ExtraCritique['extra'];
}

const order = (id: string) => id.split('.').map(Number);

const LABS: CritiqueEntry[] = Object.entries(files)
	.map(([path, critique]) => {
		const folder = path.split('/').at(-2)!;
		return { folder, id: critique.lab, slug: labSlug(critique.lab), critique };
	})
	.sort((a, b) => {
		const [x, y] = [order(a.id), order(b.id)];
		return x[0] - y[0] || (x[1] ?? 0) - (y[1] ?? 0);
	});

const EXTRAS: CritiqueEntry[] = Object.entries(extraFiles)
	.map(([path, critique]) => ({
		folder: path.split('/').at(-1)!.replace(/\.json$/, ''),
		id: critique.lab,
		slug: labSlug(critique.lab),
		critique,
		extra: critique.extra,
	}))
	.sort((a, b) => a.id.localeCompare(b.id));

/** Lab critiques in lab order, then the extras. */
export const CRITIQUES: CritiqueEntry[] = [...LABS, ...EXTRAS];

/** Accepts a lab id (0.1), a URL slug (0-1) or a folder name (0.1-first-tool). */
export function findCritique(lab: string): CritiqueEntry | undefined {
	return CRITIQUES.find((e) => e.id === lab || e.slug === lab || e.folder === lab);
}

export function labTitle(lang: Lang, id: string): string | undefined {
	return (t(lang).labs as Record<string, { title: string }>)[id]?.title;
}

/** Lesson page of a lab: /m0/0-1/ (and /es/m0/0-1/). */
export function lessonHref(lang: Lang, id: string): string {
	return href(lang, `m${id.split('.')[0]}/${labSlug(id)}/`);
}

export function critiqueHref(lang: Lang, slug?: string): string {
	return href(lang, slug ? `critiques/${slug}/` : 'critiques/');
}

export const fill = (s: string, vars: Record<string, string | number>) =>
	s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));
