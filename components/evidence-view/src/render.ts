// Markup of the evidence view as an HTML string (no DOM), so a site renders it at build time with the first
// claim already selected and highlighted; the browser only attaches behaviour (viewer.ts).
import {
	type Claim,
	type EvidenceDoc,
	type Lang,
	type Role,
	type Source,
	type Span,
	type Verdict,
	ROLES,
	VERDICTS,
	allClaims,
	escapeHtml as esc,
	fill,
	foldSource,
	lineRoles,
	pick,
	segmentLine,
	spansOn,
	tally,
	whereOf,
} from './core.ts';

export interface EvidenceLabels {
	source: string;
	claims: string;
	verdicts: Record<Verdict, string>;
	rejected: string;
	roles: Record<Role, string>;
	legend: string;
	hint: string;
	status: string;
	checker: string;
	line: string;
	fold: { one: string; other: string };
	ariaSource: string;
	ariaClaims: string;
	provenance: string;
}

export const DEFAULT_LABELS: EvidenceLabels = {
	source: 'Source',
	claims: 'Claims',
	verdicts: { supported: 'Supported', not_in_source: 'Not in source', wrong_value: 'Wrong value' },
	rejected: 'Rejected',
	roles: {
		quote: 'Text the claim cites',
		value: 'What the source actually writes',
		context: 'Rest of the cited block',
	},
	legend: 'Legend',
	hint: 'Hover over or select a claim to highlight the source text it rests on. Arrow keys move between claims.',
	status: 'Highlighted in the source: {where}',
	checker: 'Checker output',
	line: 'l.',
	fold: { one: 'Show {n} more line', other: 'Show {n} more lines' },
	ariaSource: 'Source text',
	ariaClaims: 'Claims, each with the checker verdict',
	provenance: 'Verdicts from {checker}, run by {script}.',
};

export interface RenderOptions {
	lang: Lang;
	labels?: Partial<EvidenceLabels>;
	/** Level of the view's title; group headings are one level below. Default 3. */
	headingLevel?: 2 | 3 | 4 | 5;
	/** Claim selected on load. Default: the first claim. */
	selected?: string;
}

export function resolveLabels(labels?: Partial<EvidenceLabels>): EvidenceLabels {
	const l = labels ?? {};
	return {
		...DEFAULT_LABELS,
		...l,
		verdicts: { ...DEFAULT_LABELS.verdicts, ...(l.verdicts ?? {}) },
		roles: { ...DEFAULT_LABELS.roles, ...(l.roles ?? {}) },
		fold: { ...DEFAULT_LABELS.fold, ...(l.fold ?? {}) },
	};
}

const ICON: Record<Verdict, string> = { supported: '✓', not_in_source: '✗', wrong_value: '≠' };

export function verdictBadge(v: Verdict, labels: EvidenceLabels, count?: number): string {
	const n = count === undefined ? '' : ` <b class="ev-count">${count}</b>`;
	return `<span class="ev-badge ev-badge--${v}"><span class="ev-icon" aria-hidden="true">${ICON[v]}</span>${esc(labels.verdicts[v])}${n}</span>`;
}

/** Inner HTML of one source line with a claim's spans marked. */
export function renderLineText(text: string, spans: Span[]): string {
	return segmentLine(text, spans)
		.map((seg) =>
			seg.roles.length ? `<mark class="ev-m ${seg.roles.map((r) => `ev-m--${r}`).join(' ')}">${esc(seg.text)}</mark>` : esc(seg.text),
		)
		.join('');
}

/** Classes a line carries for a claim: ev-line--context, ev-line--cited. */
export function lineClasses(spans: Span[]): string[] {
	return lineRoles(spans).map((r) => `ev-line--${r}`);
}

function renderSource(src: Source, claims: Claim[], selected: Claim | undefined, o: Required<Pick<RenderOptions, 'lang'>> & { labels: EvidenceLabels }): string {
	const line = (n: number, text: string, hidden: boolean) => {
		const spans = spansOn(selected, src.id, n);
		const cls = ['ev-line', ...lineClasses(spans)].join(' ');
		const ln = src.numbered ? `<span class="ev-ln">${n}</span>` : '';
		return `<li class="${cls}" data-ev-src="${esc(src.id)}" data-ev-line="${n}"${hidden ? ' hidden' : ''}>${ln}<span class="ev-lt">${renderLineText(text, spans)}</span></li>`;
	};
	const pieces = foldSource(src, claims)
		.map((p) => {
			if (p.kind === 'line') return line(p.line.n, p.line.text, false);
			const n = p.lines.length;
			const label = fill(n === 1 ? o.labels.fold.one : o.labels.fold.other, { n });
			return (
				`<li class="ev-fold"><button type="button" class="ev-fold-btn" data-ev-fold aria-expanded="false">` +
				`<span aria-hidden="true">⋯</span> ${esc(label)}</button></li>` +
				p.lines.map((l) => line(l.n, l.text, true)).join('')
			);
		})
		.join('');
	const meta = pick(src.meta, o.lang);
	return (
		`<div class="ev-doc" data-ev-source="${esc(src.id)}">` +
		`<p class="ev-doc-label">${esc(pick(src.label, o.lang))}</p>` +
		(meta ? `<p class="ev-doc-meta">${esc(meta)}</p>` : '') +
		`<ol class="ev-lines${src.mono ? ' ev-lines--mono' : ''}${src.numbered ? ' ev-lines--numbered' : ''}">${pieces}</ol></div>`
	);
}

function renderClaim(c: Claim, selected: boolean, o: { lang: Lang; labels: EvidenceLabels }): string {
	const fields = (c.fields ?? [])
		.map(
			(f) =>
				`<span class="ev-field"><span class="ev-field-label">${esc(pick(f.label, o.lang))}</span> <span class="ev-field-value">${esc(f.value)}</span></span>`,
		)
		.join('');
	const rejected = c.rejected ? `<span class="ev-rejected">${esc(o.labels.rejected)}</span>` : '';
	const checker = c.checker
		? `<span class="ev-checker"><span class="ev-checker-label">${esc(o.labels.checker)}</span> <code>${esc(c.checker)}</code></span>`
		: '';
	return (
		`<li class="ev-item"><button type="button" class="ev-claim ev-claim--${c.verdict}" data-ev-claim="${esc(c.id)}" aria-pressed="${selected}">` +
		`<span class="ev-claim-top">${c.head ? `<span class="ev-claim-head">${esc(c.head)}</span>` : ''}` +
		`<span class="ev-badges">${verdictBadge(c.verdict, o.labels)}${rejected}</span></span>` +
		`<span class="ev-claim-text">${esc(pick(c.text, o.lang))}</span>` +
		(fields ? `<span class="ev-fields">${fields}</span>` : '') +
		`<span class="ev-reason">${esc(pick(c.reason, o.lang))}</span>` +
		checker +
		`</button></li>`
	);
}

export function statusText(doc: EvidenceDoc, claim: Claim, lang: Lang, labels: EvidenceLabels): string {
	const name = claim.head ?? pick(claim.text, lang).slice(0, 40);
	return fill(labels.status, { claim: name, where: whereOf(doc, claim, lang, labels.line) });
}

export function renderEvidence(doc: EvidenceDoc, options: RenderOptions): string {
	const labels = resolveLabels(options.labels);
	const lang = options.lang;
	const h = options.headingLevel ?? 3;
	const h2 = Math.min(6, h + 1);
	const claims = allClaims(doc);
	const selected = claims.find((c) => c.id === options.selected) ?? claims[0];
	const o = { lang, labels };

	const counts = tally(claims);
	const usedRoles = ROLES.filter((r) => claims.some((c) => c.spans.some((s) => s.role === r)));
	const legend =
		`<div class="ev-legend" role="group" aria-label="${esc(labels.legend)}">` +
		VERDICTS.filter((v) => counts[v] > 0)
			.map((v) => verdictBadge(v, labels, counts[v]))
			.join('') +
		usedRoles.map((r) => `<span class="ev-key"><span class="ev-swatch ev-swatch--${r}" aria-hidden="true"></span>${esc(labels.roles[r])}</span>`).join('') +
		`</div>`;

	const title = pick(doc.title, lang);
	const prompt = doc.prompt
		? `<p class="ev-prompt"><span class="ev-prompt-label">${esc(pick(doc.prompt.label, lang))}</span> <q>${esc(pick(doc.prompt.text, lang))}</q></p>`
		: '';

	const sources = doc.sources.map((s) => renderSource(s, claims, selected, o)).join('');
	const groups = doc.groups
		.map((g) => {
			const note = pick(g.note, lang);
			return (
				`<section class="ev-group" data-ev-group="${esc(g.id)}">` +
				`<h${h2} class="ev-group-label">${esc(pick(g.label, lang))}</h${h2}>` +
				(note ? `<p class="ev-group-note">${esc(note)}</p>` : '') +
				`<ul class="ev-list">${g.claims.map((c) => renderClaim(c, c === selected, o)).join('')}</ul></section>`
			);
		})
		.join('');

	const p = doc.provenance;
	const foot = [
		p?.checker && p?.script ? esc(fill(labels.provenance, { checker: p.checker, script: p.script })) : '',
		p?.credit ? esc(p.credit) : '',
	]
		.filter(Boolean)
		.map((t) => `<span>${t}</span>`)
		.join(' ');

	return (
		`<section class="ev" data-ev="${esc(doc.id)}">` +
		`<header class="ev-head">` +
		(title ? `<h${h} class="ev-title">${esc(title)}</h${h}>` : '') +
		prompt +
		legend +
		`<p class="ev-hint">${esc(labels.hint)}</p>` +
		`</header>` +
		`<div class="ev-body">` +
		`<div class="ev-srcwrap"><p class="ev-panel-label">${esc(labels.source)}</p>` +
		`<p class="ev-status" aria-live="polite" data-ev-status>${selected ? esc(statusText(doc, selected, lang, labels)) : ''}</p>` +
		`<div class="ev-src" role="region" aria-label="${esc(labels.ariaSource)}" tabindex="0" data-ev-panel>${sources}</div></div>` +
		`<div class="ev-claims" role="group" aria-label="${esc(labels.ariaClaims)}"><p class="ev-panel-label">${esc(labels.claims)}</p>${groups}</div>` +
		`</div>` +
		(foot ? `<p class="ev-foot">${foot}</p>` : '') +
		`</section>`
	);
}
