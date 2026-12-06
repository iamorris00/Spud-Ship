// Pure, DOM-free logic for the clickable pipeline diagram: contract types, edges, loop geometry,
// keyboard navigation and the play/pause state machine. Runs in the browser and in Node tests.

export type PipelineLayout = 'loop' | 'linear';

export interface PipelineStage {
	id: string;
	title: string;
	/** What happens at this stage. */
	body: string;
	/** "What to watch": the question a reviewer should ask here. */
	watch?: string;
	/** A short monospace snippet (newlines kept). */
	example?: string;
}

export interface PipelineEdge {
	from: string;
	to: string;
	label?: string;
}

export type VerdictStatus = 'pass' | 'fail' | 'refused';

/** Optional footer: one status line with a badge, e.g. what the pipeline decided on a real input. */
export interface PipelineVerdict {
	status: VerdictStatus;
	/** The status line (plain text). */
	text: string;
	/** Badge text; default: the `verdictPass` / `verdictFail` / `verdictRefused` label. */
	badge?: string;
	/** Small heading before the badge; default: the `verdict` label. */
	title?: string;
}

/** The input contract. All strings arrive already translated. */
export interface PipelineSpec {
	id: string;
	layout: PipelineLayout;
	stages: PipelineStage[];
	/** Defaults to consecutive stages, plus last → first for "loop". Only neighbour edges are drawn. */
	edges?: PipelineEdge[];
	/** Stage id selected when the diagram opens, so the panel starts filled. Unknown ids are ignored. */
	defaultStage?: string;
	/** Optional footer under the diagram and panel. */
	verdict?: PipelineVerdict;
}

/** Index of `spec.defaultStage`, or -1 when it is absent or names no stage. */
export function defaultIndex(spec: Pick<PipelineSpec, 'stages' | 'defaultStage'>): number {
	if (spec.defaultStage === undefined) return -1;
	return spec.stages.findIndex((s) => s.id === spec.defaultStage);
}

const VERDICTS: readonly VerdictStatus[] = ['pass', 'fail', 'refused'];

/** The verdict to draw, or null: an unknown status or an empty text draws nothing. */
export function resolveVerdict(spec: Pick<PipelineSpec, 'verdict'>): PipelineVerdict | null {
	const v = spec.verdict;
	if (!v || !VERDICTS.includes(v.status) || !v.text?.trim()) return null;
	return v;
}

export interface ResolvedEdge extends PipelineEdge {
	fromIndex: number;
	toIndex: number;
	/** The loop's closing arrow (last → first). */
	isReturn: boolean;
}

/** Edges the layout can draw: i → i+1, and (loop only) last → first. Unknown or non-neighbour edges are dropped. */
export function resolveEdges(spec: PipelineSpec): ResolvedEdge[] {
	const n = spec.stages.length;
	const index = new Map(spec.stages.map((s, i) => [s.id, i]));
	const edges =
		spec.edges ??
		spec.stages.flatMap((s, i): PipelineEdge[] => {
			const next = spec.stages[i + 1] ?? (spec.layout === 'loop' && n > 1 ? spec.stages[0] : undefined);
			return next ? [{ from: s.id, to: next.id }] : [];
		});
	const out: ResolvedEdge[] = [];
	for (const e of edges) {
		const a = index.get(e.from);
		const b = index.get(e.to);
		if (a === undefined || b === undefined) continue;
		const isReturn = spec.layout === 'loop' && n > 1 && a === n - 1 && b === 0;
		if (b !== a + 1 && !isReturn) continue;
		out.push({ ...e, fromIndex: a, toIndex: b, isReturn });
	}
	return out;
}

// ---- keyboard navigation ----------------------------------------------------------------

/**
 * Stage to move to for a key press, or null if the key is not a navigation key.
 * Right/Down = next, Left/Up = previous, Home/End = first/last. "loop" wraps around; "linear" stops at the ends.
 * `current` -1 means nothing selected yet: "next" goes to the first stage, "previous" to the last.
 */
export function navigate(key: string, current: number, n: number, layout: PipelineLayout): number | null {
	if (n <= 0) return null;
	const wrap = layout === 'loop';
	switch (key) {
		case 'ArrowRight':
		case 'ArrowDown':
			if (current < 0) return 0;
			return current >= n - 1 ? (wrap ? 0 : n - 1) : current + 1;
		case 'ArrowLeft':
		case 'ArrowUp':
			if (current < 0) return n - 1;
			return current <= 0 ? (wrap ? n - 1 : 0) : current - 1;
		case 'Home':
			return 0;
		case 'End':
			return n - 1;
		default:
			return null;
	}
}

/** Roving tabindex: the one stage reachable with Tab is the selected one, else the first. */
export function tabStop(current: number, n: number): number {
	return current >= 0 && current < n ? current : 0;
}

// ---- play / pause state machine ------------------------------------------------------------

export type PlayMode = 'stopped' | 'playing' | 'paused';

export interface PlayState {
	mode: PlayMode;
	/** Selected / current stage; -1 = none. */
	index: number;
	n: number;
}

export type PlayEvent =
	/** `restart`: from stopped, start at the first stage whatever is selected (used while only the default stage is shown). */
	| { type: 'play'; restart?: boolean }
	| { type: 'pause' }
	| { type: 'toggle'; restart?: boolean }
	| { type: 'tick' }
	| { type: 'select'; index: number }
	| { type: 'clear' };

/** Stopped, with `index` selected (-1 = none; out-of-range values become -1). */
export function initialState(n: number, index = -1): PlayState {
	const i = Number.isInteger(index) && index >= 0 && index < n ? index : -1;
	return { mode: 'stopped', index: i, n };
}

/**
 * - play: from stopped, start at the selected stage (or the first; the last restarts at the first; `restart` always
 *   starts at the first); from paused, resume.
 * - tick (playing only): advance one stage; after the last stage, stop there (one pass, never an endless loop).
 * - pause: playing → paused. toggle: pause if playing, else play.
 * - select / clear: the user takes over; playback stops.
 */
export function reduce(state: PlayState, event: PlayEvent): PlayState {
	const { n } = state;
	switch (event.type) {
		case 'play': {
			if (n === 0 || state.mode === 'playing') return state;
			if (state.mode === 'paused') return { ...state, mode: 'playing' };
			const start = event.restart || state.index < 0 || state.index >= n - 1 ? 0 : state.index;
			return { ...state, mode: 'playing', index: start };
		}
		case 'pause':
			return state.mode === 'playing' ? { ...state, mode: 'paused' } : state;
		case 'toggle':
			return reduce(state, state.mode === 'playing' ? { type: 'pause' } : { type: 'play', restart: event.restart });
		case 'tick':
			if (state.mode !== 'playing') return state;
			return state.index < n - 1 ? { ...state, index: state.index + 1 } : { ...state, mode: 'stopped' };
		case 'select':
			return { ...state, mode: 'stopped', index: Math.max(-1, Math.min(n - 1, Math.trunc(event.index))) };
		case 'clear':
			return { ...state, mode: 'stopped', index: -1 };
	}
}

// ---- loop geometry (viewBox 0 0 100 100; angle 0 = top, clockwise) ------------------------------

export interface Point {
	x: number;
	y: number;
}

export const LOOP = { cx: 50, cy: 50, r: 33 } as const;

export function loopAngle(i: number, n: number): number {
	return (2 * Math.PI * i) / n;
}

export function loopPoint(angle: number, r: number = LOOP.r): Point {
	return { x: LOOP.cx + r * Math.sin(angle), y: LOOP.cy - r * Math.cos(angle) };
}

/** Half-size of a stage box, in viewBox units. */
export interface Half {
	w: number;
	h: number;
}

/**
 * Angle (radians, ≥ 0) one must travel along the circle from a stage centre, clockwise (dir 1) or
 * counter-clockwise (dir -1), to leave its box plus `pad`. Binary search: the arc starts inside the box and leaves it once.
 */
export function exitAngle(center: number, half: Half, pad: number, limit: number, dir: 1 | -1 = 1): number {
	const c = loopPoint(center);
	const inside = (a: number) => {
		const p = loopPoint(center + dir * a);
		return Math.abs(p.x - c.x) <= half.w + pad && Math.abs(p.y - c.y) <= half.h + pad;
	};
	if (inside(limit)) return limit;
	let lo = 0;
	let hi = limit;
	for (let k = 0; k < 24; k++) {
		const mid = (lo + hi) / 2;
		if (inside(mid)) lo = mid;
		else hi = mid;
	}
	return hi;
}

export interface Arc {
	d: string;
	/** Arrowhead triangle points, at the end of the arc. */
	head: string;
	/** Midpoint of the arc, pulled toward the centre (for a label). */
	label: Point;
}

const f = (v: number) => String(Math.round(v * 100) / 100);

/** Clockwise arc from stage a to stage b (b = a + 1, or the return edge), clear of both boxes. */
export function loopArc(a: number, b: number, n: number, halves: Half[], pad = 1.6, headLen = 3): Arc {
	const a0 = loopAngle(a, n);
	let a1 = loopAngle(b, n);
	if (a1 <= a0) a1 += 2 * Math.PI;
	const span = a1 - a0;
	const out = exitAngle(a0, halves[a] ?? { w: 0, h: 0 }, pad, span / 2);
	const inn = exitAngle(a1, halves[b] ?? { w: 0, h: 0 }, pad, span / 2, -1);
	// leave room for the arrowhead (the stroke stops at its base)
	const start = a0 + out;
	const tip = Math.max(start, a1 - inn);
	const base = Math.max(start, tip - headLen / LOOP.r);
	const p0 = loopPoint(start);
	const p1 = loopPoint(base);
	const large = base - start > Math.PI ? 1 : 0;
	const d = `M${f(p0.x)} ${f(p0.y)}A${LOOP.r} ${LOOP.r} 0 ${large} 1 ${f(p1.x)} ${f(p1.y)}`;
	const t = loopPoint(tip);
	// direction of travel at the tip (clockwise tangent) and its normal
	const dx = Math.cos(tip);
	const dy = Math.sin(tip);
	const w = headLen * 0.42;
	const bx = t.x - dx * headLen;
	const by = t.y - dy * headLen;
	const head = `${f(t.x)},${f(t.y)} ${f(bx - dy * w)},${f(by + dx * w)} ${f(bx + dy * w)},${f(by - dx * w)}`;
	const label = loopPoint((start + tip) / 2, LOOP.r - 9);
	return { d, head, label };
}
