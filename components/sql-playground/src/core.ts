// Pure, DOM-free logic for the SQL playground: run a query on a sql.js-shaped database, cap and describe the result.
// Dependency-free so it runs in the browser and in Node tests.

/** The slice of the sql.js `Database` the playground uses. */
export interface SqlDb {
	exec(sql: string): Array<{ columns: string[]; values: unknown[][] }>;
}

export interface QueryResult {
	columns: string[];
	/** At most `maxRows` rows. */
	rows: unknown[][];
	/** Rows the query returned. */
	total: number;
	/** Milliseconds spent in `exec`. */
	ms: number;
}

export interface Preset {
	id: string;
	label: string;
	sql: string;
}

/** Run `sql`. With several statements the last result is shown. Throws the database's own error message. */
export function runQuery(db: SqlDb, sql: string, maxRows = 200, now: () => number = () => Date.now()): QueryResult {
	const text = sql.trim();
	if (!text) throw new Error('Empty query');
	const t0 = now();
	const results = db.exec(text);
	const ms = now() - t0;
	const last = results[results.length - 1];
	if (!last) return { columns: [], rows: [], total: 0, ms };
	return { columns: last.columns, rows: last.values.slice(0, maxRows), total: last.values.length, ms };
}

/** Cell text. A NULL is `null` (the table shows it as NULL, never as 0); numbers keep at most 3 decimals. */
export function formatCell(v: unknown): string | null {
	if (v === null || v === undefined) return null;
	if (typeof v === 'number') return Number.isInteger(v) ? String(v) : String(Math.round(v * 1000) / 1000);
	if (v instanceof Uint8Array) return `<${v.length} bytes>`;
	return String(v);
}

/** Replace `{name}` placeholders in a label. */
export function fill(template: string, values: Record<string, string | number>): string {
	return template.replace(/\{(\w+)\}/g, (m, k: string) => (k in values ? String(values[k]) : m));
}
