// Renders the tile gallery to an HTML string (build time or browser). All visible text comes from `labels`.
import { barPercent, fmt, sameFacies, validateSpec, type TileItem, type TileQuery, type TileSpec } from './core.ts';

export interface TileLabels {
	/** Facies names, in class order. */
	classes: string[];
	tabs: string;
	query: string;
	neighbours: string;
	/** "inline {n}" */
	inline: string;
	/** "similarity {s}" */
	similarity: string;
	same: string;
	different: string;
	mixTitle: string;
	legend: string;
	/** "Held-out tiles of this facies: {p}% of the 5 answers show the same facies; picking at random, {c}%." */
	precision: string;
	/** "Tile at inline {n}, mostly {facies}" */
	alt: string;
	tileSize: string;
	chartTitle: string;
	chartNote: string;
	/** Name of the "all" category. */
	all: string;
	/** Series names by series id. */
	series: Record<string, string>;
}

const esc = (s: unknown): string => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const fill = (tpl: string, vars: Record<string, string | number>): string => tpl.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));
const pct = (v: number): string => String(Math.round(v * 100));

function tile(spec: TileSpec, L: TileLabels, q: TileQuery, t: TileItem, isQuery: boolean): string {
	const name = L.classes[t.label];
	const color = spec.classes[t.label].color;
	const mark = isQuery ? '' : sameFacies(q, t) ? `<span class="tg-mark tg-mark--yes">✓ ${esc(L.same)}</span>` : `<span class="tg-mark tg-mark--no">✗ ${esc(L.different)}</span>`;
	const segs = t.mix
		.map((v, i) => (v > 0 ? `<span style="width:${(v * 100).toFixed(1)}%;background:${spec.classes[i].color}" title="${esc(L.classes[i])} ${pct(v)}%"></span>` : ''))
		.join('');
	const meta = [t.inline !== undefined ? fill(L.inline, { n: t.inline }) : '', t.sim !== undefined ? fill(L.similarity, { s: fmt(t.sim) }) : '']
		.filter(Boolean)
		.join(' · ');
	return `<figure class="tg-tile${isQuery ? ' tg-tile--query' : ''}">
<img src="${esc(t.img)}" width="64" height="64" alt="${esc(fill(L.alt, { n: t.inline ?? '', facies: name }))}" style="border-color:${color}">
<figcaption><strong class="tg-name"><i style="background:${color}"></i>${esc(name)}</strong>${mark}<span class="tg-meta">${esc(meta)}</span>
<span class="tg-mix" role="img" aria-label="${esc(L.mixTitle)}: ${esc(t.mix.map((v, i) => (v >= 0.005 ? `${L.classes[i]} ${pct(v)}%` : '')).filter(Boolean).join(', '))}">${segs}</span></figcaption></figure>`;
}

function panel(spec: TileSpec, L: TileLabels, q: TileQuery, i: number, uid: string): string {
	const prec =
		q.precision_at_5 === null || q.precision_at_5 === undefined
			? ''
			: `<p class="tg-prec">${esc(fill(L.precision, { p: pct(q.precision_at_5), c: pct(q.chance ?? 0) }))}</p>`;
	return `<div class="tg-panel" role="tabpanel" id="${uid}-p${i}" aria-labelledby="${uid}-t${i}" data-tg-panel="${i}">
<div class="tg-row"><div class="tg-col"><h4 class="tg-h">${esc(L.query)}</h4>${tile(spec, L, q, q.query, true)}</div>
<div class="tg-col tg-col--wide"><h4 class="tg-h">${esc(L.neighbours)}</h4><div class="tg-neigh">${q.neighbours.map((n) => tile(spec, L, q, n, false)).join('')}</div></div></div>${prec}</div>`;
}

function chart(spec: TileSpec, L: TileLabels): string {
	const c = spec.chart;
	if (!c) return '';
	const groups = c.categories
		.map((cat, ci) => {
			const name = cat === 'all' ? L.all : L.classes[cat];
			const swatch = cat === 'all' ? '' : `<i style="background:${spec.classes[cat].color}"></i>`;
			const bars = c.series
				.map((s, si) => {
					const v = s.values[ci];
					return `<li class="tg-bar tg-bar--s${si}${s.ref ? ' tg-bar--ref' : ''}"><span class="tg-bar-name">${esc(L.series[s.id] ?? s.id)}</span><span class="tg-bar-track"><span class="tg-bar-fill" style="width:${barPercent(v)}%"></span></span><span class="tg-bar-val">${fmt(v)}</span></li>`;
				})
				.join('');
			return `<li class="tg-group"><p class="tg-group-name">${swatch}${esc(name)}</p><ul class="tg-bars">${bars}</ul></li>`;
		})
		.join('');
	return `<section class="tg-chart"><h4 class="tg-h">${esc(L.chartTitle)}</h4><ul class="tg-groups">${groups}</ul><p class="tg-note">${esc(L.chartNote)}</p></section>`;
}

/** The whole component. The first query is the open one; the viewer script hides the others. */
export function renderTileGallery(input: TileSpec, L: TileLabels, uid = 'tg'): string {
	const spec = validateSpec(input);
	const tabs = spec.queries
		.map(
			(q, i) =>
				`<button type="button" class="tg-tab" role="tab" id="${uid}-t${i}" aria-controls="${uid}-p${i}" aria-selected="${i === 0}" tabindex="${i === 0 ? 0 : -1}" data-tg-tab="${i}"><i style="background:${spec.classes[q.facies].color}"></i>${esc(L.classes[q.facies])}</button>`,
		)
		.join('');
	const legend = spec.classes.map((c) => `<li><i style="background:${c.color}"></i>${esc(L.classes[c.id])}</li>`).join('');
	return `<div class="tg" data-tg>
<div class="tg-tabs" role="tablist" aria-label="${esc(L.tabs)}">${tabs}</div>
${spec.queries.map((q, i) => panel(spec, L, q, i, uid)).join('\n')}
<p class="tg-note">${esc(L.tileSize)}</p>
<ul class="tg-legend" aria-label="${esc(L.legend)}">${legend}</ul>
${chart(spec, L)}
</div>`;
}
