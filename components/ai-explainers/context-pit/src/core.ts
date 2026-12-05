// Pure logic for "the agent's mud pit": approximate token counts, the real example strings, and which
// items a typical context policy keeps, summarizes, cuts or drops when the pit overflows.
import { rng, type Lang } from '../../shared/util.ts';

export type ItemRole = 'text' | 'chat' | 'file';
export type ItemId = 'message' | 'agents' | 'lasHeader' | 'chat' | 'qcOutput' | 'lasFile' | 'offsetFile';

export interface PitItem {
	id: ItemId;
	text: string;
	/** Approximate characters per token for this text (see `charsPerToken`). */
	cpt: number;
	role: ItemRole;
	/** Never summarized, cut or dropped once in the pit (your message, AGENTS.md). */
	pinned: boolean;
	/** Line count, for files: used to say which lines the agent never saw. */
	lines?: number;
}

export type Status = 'kept' | 'summarized' | 'truncated' | 'dropped';

export interface FitItem {
	id: ItemId;
	status: Status;
	original: number;
	tokens: number;
	/** For a cut file: lines 1..head and tailFrom..total were seen. */
	cut?: { total: number; head: number; tailFrom: number };
}

export interface FitResult {
	items: FitItem[];
	/** Tokens in the pit after the policy ran. */
	used: number;
	/** Tokens of everything that was added, before the policy. */
	original: number;
	capacity: number;
	overflowed: boolean;
}

/** Default teaching pit: small on purpose so one log file overflows it. */
export const CAPACITY = 16000;
/** A summary keeps about this share of the conversation. */
export const SUMMARY_SHARE = 0.1;
/** A cut file keeps at least this share (head and tail) before anything is dropped. */
export const MIN_FILE_SHARE = 0.1;

/**
 * Approximate characters per token. English prose ≈ 4; Spanish prose and number-heavy text
 * (LAS data, JSON) cut into more tokens, ≈ 3. Real tokenizers differ by model: label it approximate.
 */
export function charsPerToken(kind: 'prose' | 'data', lang: Lang): number {
	if (kind === 'data') return 3;
	return lang === 'es' ? 3 : 4;
}

/** Characters counted as Unicode code points (so "°" or "³" count once). */
export function charCount(text: string): number {
	return [...text].length;
}

export function estimateTokens(text: string, cpt: number): number {
	const c = charCount(text);
	return c === 0 ? 0 : Math.ceil(c / cpt);
}

export function tokensOf(item: PitItem): number {
	return estimateTokens(item.text, item.cpt);
}

/**
 * Run a typical context policy over the items, in the order they were added:
 * 1. pinned items always stay; 2. older chat is summarized; 3. the biggest file is cut in the middle
 * (keeping head and tail, at least MIN_FILE_SHARE); 4. the oldest unpinned items are dropped.
 */
export function fitContext(items: PitItem[], capacity = CAPACITY): FitResult {
	const out: FitItem[] = items.map((it) => {
		const t = tokensOf(it);
		return { id: it.id, status: 'kept', original: t, tokens: t };
	});
	const original = out.reduce((s, x) => s + x.original, 0);
	const used = () => out.reduce((s, x) => s + (x.status === 'dropped' ? 0 : x.tokens), 0);

	if (used() > capacity) {
		items.forEach((it, i) => {
			if (it.role === 'chat' && !it.pinned) {
				out[i].tokens = Math.ceil(out[i].original * SUMMARY_SHARE);
				out[i].status = 'summarized';
			}
		});
	}
	// the newest file (the one just read) is cut in the middle, down to MIN_FILE_SHARE at most
	let cutAt = -1;
	if (used() > capacity) {
		for (let i = items.length - 1; i >= 0; i--) {
			if (items[i].role === 'file' && !items[i].pinned) {
				cutAt = i;
				break;
			}
		}
		if (cutAt >= 0) {
			const f = out[cutAt];
			f.tokens = Math.max(Math.ceil(f.original * MIN_FILE_SHARE), f.tokens - (used() - capacity));
			f.status = 'truncated';
		}
	}
	// still over: drop the oldest unpinned items (the file being cut goes last)
	const dropOrder = items.map((_, i) => i).filter((i) => !items[i].pinned && i !== cutAt);
	if (cutAt >= 0) dropOrder.push(cutAt);
	for (const i of dropOrder) {
		if (used() <= capacity) break;
		out[i].status = 'dropped';
		out[i].tokens = 0;
	}
	// a cut file takes back any room the drops freed
	if (cutAt >= 0 && out[cutAt].status === 'truncated') {
		const f = out[cutAt];
		f.tokens = Math.min(f.original, f.tokens + Math.max(0, capacity - used()));
		if (f.tokens === f.original) f.status = 'kept';
		else {
			const total = items[cutAt].lines ?? 1;
			const keptLines = Math.max(2, Math.min(total - 1, Math.floor((total * f.tokens) / f.original)));
			const head = Math.ceil(keptLines / 2);
			f.cut = { total, head, tailFrom: total - (keptLines - head) + 1 };
		}
	}
	const u = used();
	return { items: out, used: u, original, capacity, overflowed: out.some((x) => x.status !== 'kept') };
}

// ---- the real example strings ------------------------------------------------------------

export interface LasDemo {
	header: string;
	data: string;
	lines: number;
}

const pad = (v: number, d: number, w = 10) => v.toFixed(d).padStart(w);

/**
 * A synthetic LAS 2.0 file (illustrative well): 2,000 data lines, 0.5 m step from 1,500 m MD.
 * GR has null runs at 1,500.0–1,532.0, 1,611.0–1,613.0, 1,780.5–1,782.0 and 2,310.5–2,322.0 m,
 * and a 3-sample spike at 2,451.0–2,452.0 m (the same intervals the tool-call explainer reports).
 */
export function makeLas(well: string, seed: number, withEvents = true, lines = 2000): LasDemo {
	const start = 1500;
	const step = 0.5;
	const stop = start + (lines - 1) * step;
	const next = rng(seed);
	const nulls = withEvents
		? [
				[1500.0, 1532.0],
				[1611.0, 1613.0],
				[1780.5, 1782.0],
				[2310.5, 2322.0],
			]
		: [];
	const header = [
		'~Version information',
		' VERS.                 2.0 : CWLS LOG ASCII STANDARD - VERSION 2.0',
		' WRAP.                  NO : ONE LINE PER DEPTH STEP',
		'~Well information',
		` STRT.M          ${start.toFixed(4)} : START DEPTH`,
		` STOP.M          ${stop.toFixed(4)} : STOP DEPTH`,
		` STEP.M             ${step.toFixed(4)} : STEP`,
		' NULL.           -999.2500 : NULL VALUE',
		' COMP.     ILLUSTRATIVE OPERATOR : COMPANY',
		` WELL.     ${well} (synthetic, for teaching) : WELL`,
		' FLD .     ILLUSTRATIVE FIELD : FIELD',
		' SRVC.     ILLUSTRATIVE LOGGING : SERVICE COMPANY',
		' DATE.     2024-03-14 : LOG DATE',
		'~Curve information',
		' DEPT.M                    : Measured depth from RKB',
		' GR  .API                  : Gamma ray',
		' RHOB.G/C3                 : Bulk density',
		' NPHI.V/V                  : Neutron porosity',
		' RDEP.OHMM                 : Deep resistivity',
		' DTC .                     : Compressional slowness (no unit given)',
		'~Parameter information',
		' EKB .M              25.0000 : Elevation of the rotary kelly bushing above MSL',
		'~A  DEPT        GR      RHOB      NPHI      RDEP       DTC',
	].join('\n');

	const rows: string[] = [];
	let gr = 70;
	for (let i = 0; i < lines; i++) {
		const d = start + i * step;
		gr += (next() - 0.5) * 6 + (80 - gr) * 0.04;
		const shaly = Math.min(1, Math.max(0, (gr - 40) / 80));
		const rhob = 2.25 + 0.3 * shaly + (next() - 0.5) * 0.04;
		const nphi = 0.12 + 0.2 * shaly + (next() - 0.5) * 0.02;
		const rdep = 2 + 18 * (1 - shaly) + next() * 2;
		const dtc = 75 + 35 * shaly + (next() - 0.5) * 4;
		let g = gr;
		if (withEvents && d >= 2451.0 && d <= 2452.0) g = 412;
		const isNull = nulls.some(([a, b]) => d >= a && d <= b);
		rows.push(
			pad(d, 4) + (isNull ? pad(-999.25, 4) : pad(g, 3)) + pad(rhob, 4) + pad(nphi, 4) + pad(rdep, 4) + pad(dtc, 3),
		);
	}
	return { header, data: rows.join('\n'), lines };
}

export interface PitContent {
	lang: Lang;
	message: string;
	agents: string;
	chatTurns: string[];
	qcOutput: string;
}

export const CHAT_TURNS = 40;

/** Build the earlier conversation: CHAT_TURNS numbered turns, cycling through the sample turns. */
export function makeChat(turns: string[], n = CHAT_TURNS): string {
	if (!turns.length) return '';
	return Array.from({ length: n }, (_, i) => `[${i + 1}] ${turns[i % turns.length]}`).join('\n');
}

/** All items, in palette order. */
export function buildItems(c: PitContent): PitItem[] {
	const main = makeLas('A-12', 12);
	const offset = makeLas('A-14', 14, false);
	const prose = charsPerToken('prose', c.lang);
	const data = charsPerToken('data', c.lang);
	return [
		{ id: 'message', text: c.message, cpt: prose, role: 'text', pinned: true },
		{ id: 'agents', text: c.agents, cpt: prose, role: 'text', pinned: true },
		{ id: 'lasHeader', text: main.header, cpt: data, role: 'text', pinned: false },
		{ id: 'chat', text: makeChat(c.chatTurns), cpt: prose, role: 'chat', pinned: false },
		{ id: 'qcOutput', text: c.qcOutput, cpt: data, role: 'text', pinned: false },
		{ id: 'lasFile', text: main.data, cpt: data, role: 'file', pinned: false, lines: main.lines },
		{ id: 'offsetFile', text: offset.data, cpt: data, role: 'file', pinned: false, lines: offset.lines },
	];
}
