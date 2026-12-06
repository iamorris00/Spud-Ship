// Pure helpers for the confusion matrix. No DOM here, so node can test them.

export interface MatrixData {
	title: string;
	subtitle?: string;
	/** Class names, same order for rows (truth) and columns (prediction). */
	labels: string[];
	/** counts[truth][predicted] */
	counts: number[][];
}

export interface MatrixFile {
	matrices: MatrixData[];
}

export function validateMatrix(m: unknown): m is MatrixData {
	if (!m || typeof m !== 'object') return false;
	const { title, labels, counts } = m as MatrixData;
	if (typeof title !== 'string' || !Array.isArray(labels) || !Array.isArray(counts)) return false;
	const n = labels.length;
	if (n < 2 || !labels.every((l) => typeof l === 'string' && l.length > 0)) return false;
	if (counts.length !== n) return false;
	return counts.every((row) => Array.isArray(row) && row.length === n && row.every((v) => Number.isFinite(v) && v >= 0));
}

export function validateMatrices(d: unknown): d is MatrixFile {
	const ms = (d as MatrixFile | null)?.matrices;
	return Array.isArray(ms) && ms.length >= 1 && ms.every(validateMatrix);
}

const sum = (row: number[]) => row.reduce((a, b) => a + b, 0);

/** Each row divided by its sum (recall view). An empty row stays all zeros. */
export function rowShares(counts: number[][]): number[][] {
	return counts.map((row) => {
		const s = sum(row);
		return row.map((v) => (s > 0 ? v / s : 0));
	});
}

/** Rows (truth) per class. */
export function support(counts: number[][]): number[] {
	return counts.map(sum);
}

/** Recall per class: diagonal over row sum. null when the class has no rows. */
export function recalls(counts: number[][]): (number | null)[] {
	return counts.map((row, i) => {
		const s = sum(row);
		return s > 0 ? row[i] / s : null;
	});
}

export function accuracy(counts: number[][]): number {
	const all = counts.reduce((a, row) => a + sum(row), 0);
	const ok = counts.reduce((a, row, i) => a + row[i], 0);
	return all > 0 ? ok / all : 0;
}

/** Mean recall over the classes that have rows (equal to balanced accuracy). */
export function macroRecall(counts: number[][]): number {
	const r = recalls(counts).filter((v): v is number => v !== null);
	return r.length ? sum(r) / r.length : 0;
}
