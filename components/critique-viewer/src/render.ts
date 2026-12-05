// Markup of the critique viewer as an HTML string (no DOM), so a site can render it at build time
// and the browser only attaches behaviour (viewer.ts). Answers are in the markup but `hidden`.
import {
	type Critique,
	type Lang,
	type Mistake,
	type Tag,
	type Turn,
	codeLines,
	escapeHtml as esc,
	labSlug,
	lineRange,
	plural,
	turnKind,
} from './core.ts';

export interface CritiqueLabels {
	transcript: string;
	findings: string;
	toFind: { one: string; other: string };
	found: string;
	remaining: string;
	instructions: string;
	mistake: string;
	statusOpen: string;
	statusFound: string;
	statusShown: string;
	hint: string;
	showAnswer: string;
	answer: string;
	whyItMatters: string;
	fix: string;
	whereLines: string;
	whereTurn: string;
	notThisOne: string;
	alreadyFound: string;
	foundIt: string;
	allDone: string;
	discussion: string;
	discussionLocked: string;
	authoredNotice: string;
	roles: { user: string; agent: string; tool: string };
	codeIn: string;
	reset: string;
}

export const DEFAULT_LABELS: CritiqueLabels = {
	transcript: 'Transcript',
	findings: 'Your findings',
	toFind: { one: '{n} mistake to find', other: '{n} mistakes to find' },
	found: 'Found',
	remaining: 'Remaining',
	instructions: 'Click a line of code, or a turn, where you think the agent went wrong. Wrong guesses cost nothing.',
	mistake: 'Mistake {n}',
	statusOpen: 'Not found yet',
	statusFound: 'Found',
	statusShown: 'Answer shown',
	hint: 'Hint {n}',
	showAnswer: 'Show answer',
	answer: 'What went wrong',
	whyItMatters: 'Why it matters',
	fix: 'Fix',
	whereLines: 'Turn {turn}, lines {lines}',
	whereTurn: 'Turn {turn}',
	notThisOne: 'Not this one. Keep looking.',
	alreadyFound: 'You already found this one.',
	foundIt: 'Found: {title}',
	allDone: 'Every mistake is found or shown. Read the discussion.',
	discussion: 'Discussion',
	discussionLocked: 'The discussion opens when every mistake is found or shown.',
	authoredNotice: 'Reconstructed session: written to reproduce a common failure',
	roles: { user: 'You', agent: 'Agent', tool: 'Tool' },
	codeIn: 'Code in {file}',
	reset: 'Start again',
};

export interface RenderOptions {
	lang: Lang;
	labels?: Partial<CritiqueLabels>;
	/** Long tag names for chip tooltips, e.g. { ENG: 'Engineering' }. */
	tagNames?: Partial<Record<Tag, string>>;
	/** Level of the viewer's own headings (the page around it decides). Default 2. */
	headingLevel?: 2 | 3 | 4 | 5;
	/** Print the critique title above the viewer. Default true. */
	showTitle?: boolean;
}

export function resolveLabels(labels?: Partial<CritiqueLabels>): CritiqueLabels {
	return { ...DEFAULT_LABELS, ...labels, roles: { ...DEFAULT_LABELS.roles, ...labels?.roles } };
}

const fill = (s: string, vars: Record<string, string | number>) => s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));

export function tagChip(tag: Tag, name?: string): string {
	const title = name ? ` title="${esc(name)}"` : '';
	return `<span class="cv-tag" data-tag="${esc(tag)}"${title}>${esc(tag)}</span>`;
}

export function whereLabel(m: Mistake, labels: CritiqueLabels): string {
	return m.lines && m.lines.length ? fill(labels.whereLines, { turn: m.turn, lines: lineRange(m.lines) }) : fill(labels.whereTurn, { turn: m.turn });
}

function renderTurn(turn: Turn, lang: Lang, L: CritiqueLabels): string {
	const kind = turnKind(turn);
	const role = kind === 'tool' ? L.roles.tool : turn.role === 'user' ? L.roles.user : L.roles.agent;
	const head = (extra = '') =>
		`<div class="cv-turn-head"><span class="cv-role">${esc(role)}</span>${extra}<span class="cv-tid">${esc(turn.id)}</span></div>`;
	const attrs = `class="cv-turn cv-turn--${kind}" data-cv-turn-id="${esc(turn.id)}"`;

	if (kind === 'code') {
		const file = turn.file ?? turn.code?.lang ?? '';
		const lines = codeLines(turn.code?.content ?? '');
		const width = String(lines.length).length;
		const rows = lines
			.map(
				(src, i) =>
					`<button type="button" class="cv-line" data-cv-turn="${esc(turn.id)}" data-cv-line="${i + 1}">` +
					`<span class="cv-ln">${i + 1}</span><span class="cv-src">${src ? esc(src) : '&#8203;'}</span></button>`,
			)
			.join('');
		const fileTag = file ? `<span class="cv-file">${esc(file)}</span>` : '';
		const langTag = turn.code?.lang ? `<span class="cv-lang">${esc(turn.code.lang)}</span>` : '';
		return (
			`<li ${attrs}>${head(fileTag + langTag)}` +
			`<div class="cv-code" role="group" aria-label="${esc(fill(L.codeIn, { file: file || turn.id }))}" style="--cv-ln-w:${width}ch">${rows}</div></li>`
		);
	}

	if (kind === 'tool') {
		const out = turn.output ?? '';
		return (
			`<li ${attrs}>${head()}<button type="button" class="cv-flag cv-tool" data-cv-turn="${esc(turn.id)}">` +
			`<span class="cv-cmd">${esc(turn.command ?? '')}</span>` +
			(out ? `<span class="cv-out">${esc(out)}</span>` : '') +
			`</button></li>`
		);
	}

	const text = turn.text?.[lang] ?? turn.text?.en ?? '';
	return `<li ${attrs}>${head()}<button type="button" class="cv-flag cv-text" data-cv-turn="${esc(turn.id)}">${esc(text)}</button></li>`;
}

function renderMistake(m: Mistake, i: number, opts: RenderOptions, L: CritiqueLabels, h: number): string {
	const { lang } = opts;
	const hints = (m.hints ?? [])
		.map((hint, k) => `<li hidden data-cv-hint="${k + 1}"><span class="cv-hint-n">${esc(fill(L.hint, { n: k + 1 }))}</span> ${esc(hint[lang])}</li>`)
		.join('');
	const first = m.hints?.length ? fill(L.hint, { n: 1 }) : L.showAnswer;
	return (
		`<li class="cv-mistake" data-cv-mistake="${esc(m.id)}" data-status="open">` +
		`<div class="cv-mistake-head"><span class="cv-mistake-n">${esc(fill(L.mistake, { n: i + 1 }))}</span>` +
		`<span class="cv-status" data-cv-status>${esc(L.statusOpen)}</span></div>` +
		(hints ? `<ol class="cv-hints">${hints}</ol>` : '') +
		`<button type="button" class="cv-next" data-cv-next="${esc(m.id)}">${esc(first)}</button>` +
		`<div class="cv-reveal" hidden tabindex="-1">` +
		`<h${h} class="cv-mistake-title">${tagChip(m.tag, opts.tagNames?.[m.tag])} <span>${esc(m.title[lang])}</span></h${h}>` +
		`<p class="cv-where">${esc(whereLabel(m, L))}</p>` +
		`<dl class="cv-explain"><dt>${esc(L.answer)}</dt><dd>${esc(m.answer[lang])}</dd>` +
		`<dt>${esc(L.whyItMatters)}</dt><dd>${esc(m.why_it_matters[lang])}</dd>` +
		`<dt>${esc(L.fix)}</dt><dd>${esc(m.fix[lang])}</dd></dl></div></li>`
	);
}

/** Full viewer markup. Mount behaviour with mountCritiqueViewer(root, critique, options). */
export function renderCritique(critique: Critique, opts: RenderOptions): string {
	const L = resolveLabels(opts.labels);
	const { lang } = opts;
	const h = opts.headingLevel ?? 2;
	const id = `cv-${labSlug(critique.lab)}`;
	const total = critique.mistakes.length;

	const title = opts.showTitle === false ? '' : `<p class="cv-title">${esc(critique.title[lang])}</p>`;
	const notice = critique.provenance === 'authored' ? `<p class="cv-notice">${esc(L.authoredNotice)}</p>` : '';
	const turns = critique.turns.map((t) => renderTurn(t, lang, L)).join('');
	const mistakes = critique.mistakes.map((m, i) => renderMistake(m, i, opts, L, h + 1)).join('');
	const discussion = critique.discussion
		? `<section class="cv-discussion" aria-labelledby="${id}-disc">` +
			`<h${h + 1} id="${id}-disc" class="cv-subtitle">${esc(L.discussion)}</h${h + 1}>` +
			`<p class="cv-locked" data-cv-locked>${esc(L.discussionLocked)}</p>` +
			`<p class="cv-discussion-text" data-cv-discussion hidden>${esc(critique.discussion[lang])}</p></section>`
		: '';

	return (
		`<div class="cv" id="${id}" data-cv-lab="${esc(critique.lab)}" data-complete="false">` +
		title +
		notice +
		`<p class="cv-instructions">${esc(L.instructions)}</p>` +
		`<div class="cv-layout">` +
		`<section class="cv-transcript" aria-labelledby="${id}-tr">` +
		`<h${h} id="${id}-tr" class="cv-heading">${esc(L.transcript)}</h${h}>` +
		`<ol class="cv-turns">${turns}</ol>` +
		`<p class="cv-feedback" role="status" aria-live="polite" data-cv-feedback></p></section>` +
		`<section class="cv-panel" aria-labelledby="${id}-fd">` +
		`<h${h} id="${id}-fd" class="cv-heading">${esc(L.findings)}</h${h}>` +
		`<p class="cv-count" data-cv-count="${total}">${esc(plural(L.toFind, total))}</p>` +
		`<dl class="cv-score"><div><dt>${esc(L.found)}</dt><dd data-cv-found>0 / ${total}</dd></div>` +
		`<div><dt>${esc(L.remaining)}</dt><dd data-cv-remaining>${total}</dd></div></dl>` +
		`<ol class="cv-mistakes">${mistakes}</ol>` +
		discussion +
		`<button type="button" class="cv-reset" data-cv-reset>${esc(L.reset)}</button>` +
		`</section></div></div>`
	);
}
