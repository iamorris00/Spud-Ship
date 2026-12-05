// Learner path and lab progress, kept in this browser only (localStorage). Every access is wrapped:
// private windows and locked-down browsers throw on localStorage, and the site must still work.

export const PATHS = ['field', 'engineer', 'ds'] as const;
export type PathId = (typeof PATHS)[number];
export const DEFAULT_PATH: PathId = 'engineer';

/** Option names in .github/ISSUE_TEMPLATE/lesson-feedback.yml (the form is English-only, so are these). */
export const PATH_ISSUE_OPTION: Record<PathId, string> = {
	field: 'Field',
	engineer: 'Engineer',
	ds: 'Data scientist',
};

const PATH_KEY = 'spudship:path';
const DONE_KEY = 'spudship:done';

function read(key: string): string | null {
	try {
		return window.localStorage.getItem(key);
	} catch {
		return null;
	}
}

function write(key: string, value: string | null): boolean {
	try {
		if (value === null) window.localStorage.removeItem(key);
		else window.localStorage.setItem(key, value);
		return true;
	} catch {
		return false;
	}
}

export function isPath(v: unknown): v is PathId {
	return typeof v === 'string' && (PATHS as readonly string[]).includes(v);
}

/** The stored path, or null when nothing (valid) is stored. */
export function storedPath(): PathId | null {
	const v = read(PATH_KEY);
	return isPath(v) ? v : null;
}

export function getPath(): PathId {
	return storedPath() ?? DEFAULT_PATH;
}

/** Returns false when the browser refused to store it. */
export function setPath(p: PathId): boolean {
	return write(PATH_KEY, p);
}

export function getDone(): Set<string> {
	const raw = read(DONE_KEY);
	if (!raw) return new Set();
	try {
		const arr = JSON.parse(raw);
		return new Set(Array.isArray(arr) ? arr.filter((x): x is string => typeof x === 'string') : []);
	} catch {
		return new Set();
	}
}

/** Returns false when the browser refused to store it. */
export function setDone(lab: string, done: boolean): boolean {
	const all = getDone();
	if (done) all.add(lab);
	else all.delete(lab);
	return write(DONE_KEY, JSON.stringify([...all].sort()));
}

export function clearDone(): boolean {
	return write(DONE_KEY, null);
}

/** True when this browser lets us write and read back. */
export function storageWorks(): boolean {
	const probe = 'spudship:probe';
	if (!write(probe, '1')) return false;
	const ok = read(probe) === '1';
	write(probe, null);
	return ok;
}

/** Other tabs (or the lab page) changed path/progress. */
export function onStoreChange(fn: () => void): void {
	window.addEventListener('storage', (e) => {
		if (e.key === null || e.key === PATH_KEY || e.key === DONE_KEY) fn();
	});
}
