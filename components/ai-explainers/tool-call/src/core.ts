// Pure logic for "the agent loop with tools": the steps of one tool call, who is active, where the packet
// travels, and what the agent sees versus what you see at each step (normal run and failed tool).

export type Lane = 'you' | 'agent' | 'server';
export type StepId = 'ask' | 'decide' | 'call' | 'run' | 'result' | 'think' | 'answer';

export interface StepDef {
	id: StepId;
	/** Lane that is working at this step. */
	active: Lane;
	/** A message travelling between lanes, if any. */
	packet?: { from: Lane; to: Lane; kind: 'call' | 'result' | 'message' };
	/** How the step shows up in your chat window. */
	youKind: 'bubble' | 'status' | 'chip' | 'answer' | 'none';
	/** Agent-loop stage (the PipelineDiagram card `agent-loop`) this step belongs to. */
	loop: 'read' | 'plan' | 'act' | 'check';
}

export const STEPS: StepDef[] = [
	{ id: 'ask', active: 'you', packet: { from: 'you', to: 'agent', kind: 'message' }, youKind: 'bubble', loop: 'read' },
	{ id: 'decide', active: 'agent', youKind: 'status', loop: 'plan' },
	{ id: 'call', active: 'agent', packet: { from: 'agent', to: 'server', kind: 'call' }, youKind: 'chip', loop: 'act' },
	{ id: 'run', active: 'server', youKind: 'none', loop: 'act' },
	{ id: 'result', active: 'server', packet: { from: 'server', to: 'agent', kind: 'result' }, youKind: 'chip', loop: 'read' },
	{ id: 'think', active: 'agent', youKind: 'none', loop: 'check' },
	{ id: 'answer', active: 'agent', packet: { from: 'agent', to: 'you', kind: 'message' }, youKind: 'answer', loop: 'check' },
];

export interface StepStrings {
	caption: string;
	agent: string;
	you: string;
	failAgent?: string;
	failYou?: string;
	failVerdict?: string;
}

export interface ToolState {
	index: number;
	fail: boolean;
}

export function initial(): ToolState {
	return { index: 0, fail: false };
}

export function go(s: ToolState, index: number): ToolState {
	return { ...s, index: Math.max(0, Math.min(STEPS.length - 1, index)) };
}

export function next(s: ToolState): ToolState {
	return go(s, s.index + 1);
}

export function prev(s: ToolState): ToolState {
	return go(s, s.index - 1);
}

export function setFail(s: ToolState, fail: boolean): ToolState {
	return { ...s, fail };
}

export interface YouEntry {
	step: StepId;
	kind: StepDef['youKind'];
	text: string;
	/** A claim with no evidence behind it (the failed run's answer). */
	flagged: boolean;
}

export interface Transcript {
	agent: { step: StepId; text: string }[];
	you: YouEntry[];
	verdict?: string;
}

/** Everything each side has seen up to and including the current step. */
export function transcript(s: ToolState, strings: Record<StepId, StepStrings>): Transcript {
	const agent: Transcript['agent'] = [];
	const you: YouEntry[] = [];
	let verdict: string | undefined;
	for (let i = 0; i <= s.index; i++) {
		const def = STEPS[i];
		const str = strings[def.id];
		const a = s.fail && str.failAgent !== undefined ? str.failAgent : str.agent;
		const y = s.fail && str.failYou !== undefined ? str.failYou : str.you;
		if (a) agent.push({ step: def.id, text: a });
		// the "Working…" status only shows while the agent is busy; it is gone once the answer arrives
		if (y && def.youKind !== 'none' && !(def.youKind === 'status' && s.index === STEPS.length - 1)) {
			you.push({ step: def.id, kind: def.youKind, text: y, flagged: s.fail && def.id === 'answer' });
		}
		if (s.fail && def.id === 'answer' && str.failVerdict) verdict = str.failVerdict;
	}
	return { agent, you, verdict };
}

// ---- autoplay ---------------------------------------------------------------------------------

export type PlayMode = 'stopped' | 'playing';

/** Play from the current step (or from the start if at the end). Returns the step to show first. */
export function playFrom(s: ToolState): ToolState {
	return s.index >= STEPS.length - 1 ? go(s, 0) : s;
}

/** One autoplay tick: the next step, and whether to keep playing. */
export function tick(s: ToolState): { state: ToolState; done: boolean } {
	const n = next(s);
	return { state: n, done: n.index >= STEPS.length - 1 };
}
