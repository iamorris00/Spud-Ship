// SQL playground: textarea, Run, preset queries, results table, row count and errors, on a sql.js database fetched
// from a URL. sql.js is injected (`initSqlJs`, `wasmUrl`), so the bundler decides where the wasm lives and no CDN is used.
import { fill, formatCell, runQuery, type Preset, type SqlDb } from './core.ts';

export interface SqlPlaygroundLabels {
	run: string;
	editor: string;
	preset: string;
	presetPlaceholder: string;
	loading: string;
	ready: string;
	/** "{n} rows in {ms} ms" */
	rows: string;
	/** "{shown} of {n} rows shown" */
	truncated: string;
	noRows: string;
	error: string;
	loadError: string;
	/** Short note under the editor, e.g. keyboard shortcut and that the database is a read-only copy. */
	hint: string;
}

export const defaultLabels: SqlPlaygroundLabels = {
	run: 'Run',
	editor: 'SQL query',
	preset: 'Example queries',
	presetPlaceholder: 'Choose an example…',
	loading: 'Loading the database…',
	ready: 'Database ready.',
	rows: '{n} rows in {ms} ms',
	truncated: '{shown} of {n} rows shown',
	noRows: 'The query ran and returned no rows.',
	error: 'SQL error',
	loadError: 'Could not load the database.',
	hint: 'Ctrl+Enter runs. The database is a copy in your browser; changes disappear when you reload.',
};

export interface SqlPlaygroundOptions {
	/** `initSqlJs` from sql.js (browser build). */
	initSqlJs: (config: { locateFile: (file: string) => string }) => Promise<{ Database: new (data?: Uint8Array) => SqlDb }>;
	/** URL of sql-wasm-browser.wasm, resolved by the bundler (base path included). */
	wasmUrl: string;
	/** URL of the .sqlite file (base path included). */
	dbUrl: string;
	presets?: Preset[];
	labels?: Partial<SqlPlaygroundLabels>;
	maxRows?: number;
	/** Query shown in the editor at the start. Defaults to the first preset. */
	initialSql?: string;
}

export interface SqlPlaygroundHandle {
	/** Put `sql` in the editor and run it. */
	run(sql: string): void;
	setSql(sql: string): void;
	destroy(): void;
}

function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string): HTMLElementTagNameMap[K] {
	const e = document.createElement(tag);
	if (cls) e.className = cls;
	if (text !== undefined) e.textContent = text;
	return e;
}

let uid = 0;

export function createSqlPlayground(host: HTMLElement, options: SqlPlaygroundOptions): SqlPlaygroundHandle {
	const L = { ...defaultLabels, ...options.labels };
	const presets = options.presets ?? [];
	const maxRows = options.maxRows ?? 200;
	const id = `sqlp-${++uid}`;
	let db: SqlDb | null = null;
	let pending: string | null = null;

	host.textContent = '';
	const root = el('div', 'sqlp');
	const head = el('div', 'sqlp-head');
	const selLabel = el('label', 'sqlp-label', L.preset);
	selLabel.htmlFor = `${id}-preset`;
	const select = el('select', 'sqlp-preset');
	select.id = `${id}-preset`;
	select.append(new Option(L.presetPlaceholder, ''));
	presets.forEach((p) => select.append(new Option(p.label, p.id)));
	if (presets.length) head.append(selLabel, select);

	const edLabel = el('label', 'sqlp-label sqlp-sr', L.editor);
	edLabel.htmlFor = `${id}-sql`;
	const ta = el('textarea', 'sqlp-editor');
	ta.id = `${id}-sql`;
	ta.rows = 7;
	ta.spellcheck = false;
	ta.value = options.initialSql ?? presets[0]?.sql ?? '';
	const bar = el('div', 'sqlp-bar');
	const run = el('button', 'sqlp-run', L.run);
	run.type = 'button';
	run.disabled = true;
	const status = el('span', 'sqlp-status', L.loading);
	status.setAttribute('role', 'status');
	bar.append(run, status);
	const hint = el('p', 'sqlp-hint', L.hint);
	const err = el('pre', 'sqlp-error');
	err.setAttribute('role', 'alert');
	err.hidden = true;
	const out = el('div', 'sqlp-out');
	out.tabIndex = 0;
	root.append(head, edLabel, ta, bar, hint, err, out);
	host.append(root);

	function show(sql: string) {
		err.hidden = true;
		out.textContent = '';
		if (!db) {
			pending = sql;
			return;
		}
		try {
			const r = runQuery(db, sql, maxRows);
			status.textContent = fill(L.rows, { n: r.total, ms: Math.round(r.ms) }) + (r.total > r.rows.length ? ` · ${fill(L.truncated, { shown: r.rows.length, n: r.total })}` : '');
			if (!r.columns.length) {
				out.append(el('p', 'sqlp-empty', L.noRows));
				return;
			}
			const table = el('table', 'sqlp-table');
			const thead = el('thead');
			const hr = el('tr');
			r.columns.forEach((c) => hr.append(el('th', '', c)));
			thead.append(hr);
			const tbody = el('tbody');
			for (const row of r.rows) {
				const tr = el('tr');
				for (const v of row) {
					const text = formatCell(v);
					const td = el('td', typeof v === 'number' ? 'is-num' : text === null ? 'is-null' : '', text ?? 'NULL');
					tr.append(td);
				}
				tbody.append(tr);
			}
			table.append(thead, tbody);
			out.append(table);
		} catch (e) {
			status.textContent = L.error;
			err.textContent = e instanceof Error ? e.message : String(e);
			err.hidden = false;
		}
	}

	const onRun = () => show(ta.value);
	const onKey = (e: KeyboardEvent) => {
		if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
			e.preventDefault();
			onRun();
		}
	};
	const onPreset = () => {
		const p = presets.find((x) => x.id === select.value);
		if (p) {
			ta.value = p.sql;
			onRun();
		}
	};
	run.addEventListener('click', onRun);
	ta.addEventListener('keydown', onKey);
	select.addEventListener('change', onPreset);

	options
		.initSqlJs({ locateFile: () => options.wasmUrl })
		.then(async (SQL) => {
			const r = await fetch(options.dbUrl);
			if (!r.ok) throw new Error(String(r.status));
			db = new SQL.Database(new Uint8Array(await r.arrayBuffer()));
			run.disabled = false;
			status.textContent = L.ready;
			if (pending !== null) show(pending);
		})
		.catch(() => {
			status.textContent = L.loadError;
			err.textContent = L.loadError;
			err.hidden = false;
		});

	return {
		run(sql) {
			ta.value = sql;
			show(sql);
		},
		setSql(sql) {
			ta.value = sql;
		},
		destroy() {
			run.removeEventListener('click', onRun);
			ta.removeEventListener('keydown', onKey);
			select.removeEventListener('change', onPreset);
			host.textContent = '';
		},
	};
}
