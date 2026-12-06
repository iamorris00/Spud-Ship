import { accuracy, macroRecall, recalls, rowShares, support, validateMatrices, type MatrixData } from './core.ts';

export interface ConfusionLabels {
	truth: string;
	predicted: string;
	rows: string;
	accuracy: string;
	macroRecall: string;
	hint: string;
	cell: string; // {truth} {predicted} {count} {share}
	ariaLabel: string; // {title}
	invalid: string;
}

export interface ConfusionOptions {
	labels?: Partial<ConfusionLabels>;
}

const DEFAULTS: ConfusionLabels = {
	truth: 'True lithology',
	predicted: 'Predicted lithology',
	rows: 'rows',
	accuracy: 'Accuracy',
	macroRecall: 'Mean recall',
	hint: 'Each row adds up to 100%: the share of that true lithology that was predicted as each column. The diagonal is recall.',
	cell: 'true {truth}, predicted {predicted}: {count} rows ({share} of the true {truth})',
	ariaLabel: 'Confusion matrix: {title}',
	invalid: 'The matrix data does not have the expected shape.',
};

const pct = (v: number) => `${(v * 100).toFixed(1)}%`;
const fill = (s: string, vars: Record<string, string>) => s.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? '');

function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string): HTMLElementTagNameMap[K] {
	const e = document.createElement(tag);
	if (cls) e.className = cls;
	if (text !== undefined) e.textContent = text;
	return e;
}

function renderOne(m: MatrixData, L: ConfusionLabels): HTMLElement {
	const shares = rowShares(m.counts);
	const sup = support(m.counts);
	const rec = recalls(m.counts);
	const fig = el('figure', 'cfm-matrix');
	fig.appendChild(el('h4', 'cfm-title', m.title));
	if (m.subtitle) fig.appendChild(el('p', 'cfm-subtitle', m.subtitle));
	fig.appendChild(el('p', 'cfm-stats', `${L.accuracy} ${pct(accuracy(m.counts))} · ${L.macroRecall} ${pct(macroRecall(m.counts))}`));

	const wrap = el('div', 'cfm-scroll');
	wrap.tabIndex = 0;
	wrap.setAttribute('role', 'region');
	wrap.setAttribute('aria-label', fill(L.ariaLabel, { title: m.title }));
	const table = el('table', 'cfm-table');
	const thead = el('thead');
	const axis = el('tr');
	axis.appendChild(el('th', 'cfm-corner'));
	const pa = el('th', 'cfm-axis', L.predicted);
	pa.colSpan = m.labels.length;
	axis.appendChild(pa);
	const head = el('tr');
	head.appendChild(el('th', 'cfm-corner'));
	m.labels.forEach((name) => {
		const th = el('th', 'cfm-col');
		th.scope = 'col';
		th.appendChild(el('span', 'cfm-col-text', name));
		head.appendChild(th);
	});
	thead.append(axis, head);
	table.appendChild(thead);

	const tbody = el('tbody');
	m.labels.forEach((name, i) => {
		const tr = el('tr');
		const th = el('th', 'cfm-row');
		th.scope = 'row';
		th.appendChild(el('span', 'cfm-row-name', name));
		const r = rec[i];
		th.appendChild(el('span', 'cfm-row-n', `${sup[i].toLocaleString('en-US')} ${L.rows}${r === null ? '' : ` · ${Math.round(r * 100)}%`}`));
		tr.appendChild(th);
		m.labels.forEach((p, j) => {
			const td = el('td', i === j ? 'cfm-cell cfm-diag' : 'cfm-cell');
			const s = shares[i][j];
			td.style.setProperty('--cfm-s', Math.sqrt(s).toFixed(3));
			td.textContent = m.counts[i][j] === 0 ? '' : s >= 0.995 ? '100' : s < 0.005 ? '<1' : String(Math.round(s * 100));
			td.title = fill(L.cell, { truth: name, predicted: p, count: m.counts[i][j].toLocaleString('en-US'), share: pct(s) });
			tr.appendChild(td);
		});
		tbody.appendChild(tr);
	});
	table.appendChild(tbody);
	wrap.appendChild(table);
	const body = el('div', 'cfm-body');
	body.appendChild(el('div', 'cfm-yaxis', L.truth));
	body.appendChild(wrap);
	fig.appendChild(body);
	return fig;
}

export function createConfusionMatrix(root: HTMLElement, data: unknown, opts: ConfusionOptions = {}) {
	const L: ConfusionLabels = { ...DEFAULTS, ...opts.labels };
	root.textContent = '';
	if (!validateMatrices(data)) {
		root.textContent = L.invalid;
		return { destroy() {} };
	}
	const box = el('div', 'cfm');
	const grid = el('div', 'cfm-grid');
	data.matrices.forEach((m) => grid.appendChild(renderOne(m, L)));
	box.appendChild(grid);
	box.appendChild(el('p', 'cfm-hint', L.hint));
	root.appendChild(box);
	return { destroy: () => (root.textContent = '') };
}
