// "The agent loop with tools": one MCP tool call, step by step; what the agent sees vs what you see.
import { button, el, fill, liveRegion, nextId, reducedMotion } from '../../shared/util.ts';
import { go, initial, next, playFrom, prev, setFail, STEPS, tick, transcript, type Lane, type StepId, type StepStrings, type ToolState } from './core.ts';

export * from './core.ts';

export interface ToolCallLabels {
	lanes: Record<Lane, string>;
	diagramAria: string;
	agentSees: string;
	youSee: string;
	agentEmpty: string;
	youEmpty: string;
	failToggle: string;
	failNote: string;
	illustrative: string;
	tag: string;
	tagHint: string;
	packetCall: string;
	packetResult: string;
	prev: string;
	next: string;
	play: string;
	pause: string;
	stepOf: string;
	/** "The agent loop" and its stage titles (shared with the agent-loop pipeline card). */
	loopTitle: string;
	loopStages: Record<'read' | 'plan' | 'act' | 'check', string>;
	steps: Record<StepId, StepStrings>;
}

export interface ToolCallOptions {
	labels: ToolCallLabels;
	/** Autoplay step time in ms (default 3800). */
	dwellMs?: number;
}

export interface ToolCallHandle {
	state(): ToolState;
	go(index: number): void;
	setFail(fail: boolean): void;
	destroy(): void;
}

const CENTER: Record<Lane, number> = { you: 1 / 6, agent: 3 / 6, server: 5 / 6 };

export function createToolCall(root: HTMLElement, opts: ToolCallOptions): ToolCallHandle {
	const L = opts.labels;
	const dwell = opts.dwellMs ?? 3800;
	let state = initial();
	let timer: ReturnType<typeof setInterval> | undefined;

	root.classList.add('aix', 'aix-tc');
	root.textContent = '';

	// controls
	const controls = el('div', 'aix-row aix-tc-controls');
	const bPrev = button('aix-btn', L.prev);
	const bNext = button('aix-btn', L.next);
	const bPlay = button('aix-btn', L.play);
	const counter = el('span', 'aix-mono aix-tc-counter');
	const failId = nextId('aix-tc-fail');
	const failLabel = el('label', 'aix-check');
	failLabel.htmlFor = failId;
	const failBox = el('input');
	failBox.type = 'checkbox';
	failBox.id = failId;
	failLabel.append(failBox, el('span', undefined, L.failToggle));
	controls.append(bPrev, bNext, bPlay, counter, failLabel);
	const failNote = el('p', 'aix-note aix-tc-failnote', L.failNote);

	// lanes
	const stage = el('div', 'aix-tc-stage');
	stage.setAttribute('role', 'img');
	stage.setAttribute('aria-label', L.diagramAria);
	const laneEls = {} as Record<Lane, HTMLDivElement>;
	for (const lane of ['you', 'agent', 'server'] as Lane[]) {
		const d = el('div', `aix-tc-lane aix-tc-lane-${lane}`);
		d.append(el('span', 'aix-tc-lane-name', L.lanes[lane]));
		if (lane === 'server') d.append(el('span', 'aix-tc-lane-sub aix-mono', 'las_qc(path)'));
		laneEls[lane] = d;
		stage.append(d);
	}
	const wire = el('div', 'aix-tc-wire');
	const packet = el('div', 'aix-tc-packet');
	stage.append(wire, packet);

	const loopChip = el('p', 'aix-tc-loop aix-mono');
	const caption = el('p', 'aix-tc-caption');

	// panels
	const panels = el('div', 'aix-tc-panels');
	const agentPanel = el('section', 'aix-tc-panel aix-tc-agent');
	const agentHead = el('p', 'aix-label', L.agentSees);
	const agentLog = el('div', 'aix-tc-log');
	agentLog.tabIndex = 0;
	agentLog.setAttribute('aria-label', L.agentSees);
	agentPanel.append(agentHead, agentLog);
	const youPanel = el('section', 'aix-tc-panel aix-tc-you');
	const youHead = el('p', 'aix-label', L.youSee);
	const youLog = el('div', 'aix-tc-chat');
	youPanel.append(youHead, youLog);
	panels.append(agentPanel, youPanel);

	const verdict = el('p', 'aix-callout aix-tc-verdict');
	verdict.hidden = true;
	const note = el('p', 'aix-note', L.illustrative);
	const live = liveRegion();

	root.append(controls, failNote, stage, loopChip, caption, panels, verdict, note, live);

	function stop(): void {
		if (timer !== undefined) clearInterval(timer);
		timer = undefined;
		bPlay.textContent = L.play;
		bPlay.setAttribute('aria-pressed', 'false');
	}

	function movePacket(animate: boolean): void {
		const def = STEPS[state.index];
		if (!def.packet) {
			packet.hidden = true;
			return;
		}
		packet.hidden = false;
		packet.textContent = def.packet.kind === 'call' ? L.packetCall : def.packet.kind === 'result' ? L.packetResult : '';
		packet.classList.toggle('aix-tc-packet-dot', def.packet.kind === 'message');
		packet.classList.toggle('aix-tc-packet-bad', state.fail && def.packet.kind === 'result');
		const to = `${CENTER[def.packet.to] * 100}%`;
		if (!animate || reducedMotion()) {
			packet.style.transition = 'none';
			packet.style.left = to;
			return;
		}
		packet.style.transition = 'none';
		packet.style.left = `${CENTER[def.packet.from] * 100}%`;
		void packet.offsetWidth; // restart from the sender
		packet.style.transition = '';
		packet.style.left = to;
	}

	function render(animate = true, announce = true): void {
		const def = STEPS[state.index];
		const str = L.steps[def.id];
		counter.textContent = fill(L.stepOf, { n: state.index + 1, total: STEPS.length });
		bPrev.disabled = state.index === 0;
		bNext.disabled = state.index === STEPS.length - 1;
		failBox.checked = state.fail;
		failNote.hidden = !state.fail;
		for (const lane of Object.keys(laneEls) as Lane[]) laneEls[lane].classList.toggle('aix-tc-active', lane === def.active);
		laneEls.server.classList.toggle('aix-tc-failed', state.fail && state.index >= 3);
		movePacket(animate);
		loopChip.textContent = `${L.loopTitle} · ${L.loopStages[def.loop]}`;
		caption.textContent = str.caption;

		const tr = transcript(state, L.steps);
		agentLog.textContent = '';
		if (!tr.agent.length) agentLog.append(el('p', 'aix-note', L.agentEmpty));
		tr.agent.forEach((a, i) => {
			const pre = el('pre', 'aix-tc-block');
			pre.textContent = a.text;
			if (i === tr.agent.length - 1 && a.step === def.id) pre.classList.add('aix-tc-new');
			agentLog.append(pre);
		});
		agentLog.scrollTop = agentLog.scrollHeight;

		youLog.textContent = '';
		if (!tr.you.length) youLog.append(el('p', 'aix-note', L.youEmpty));
		for (const y of tr.you) {
			const m = el('div', `aix-tc-msg aix-tc-${y.kind}${y.step === 'ask' ? ' aix-tc-mine' : ''}`);
			if (y.flagged) {
				m.classList.add('aix-tc-flagged');
				const tag = el('span', 'aix-tag', L.tag);
				tag.title = L.tagHint;
				m.append(tag, ' ');
			}
			m.append(y.text);
			if (y.step === def.id) m.classList.add('aix-tc-new');
			youLog.append(m);
		}

		verdict.hidden = !tr.verdict;
		verdict.textContent = '';
		if (tr.verdict) {
			const tag = el('span', 'aix-tag', L.tag);
			tag.title = L.tagHint;
			verdict.append(tag, ` ${tr.verdict}`);
		}
		if (announce) live.textContent = `${counter.textContent}. ${str.caption}${tr.verdict ? ` ${tr.verdict}` : ''}`;
	}

	function set(s: ToolState, animate = true): void {
		state = s;
		render(animate);
	}

	bPrev.addEventListener('click', () => {
		stop();
		set(prev(state), false);
	});
	bNext.addEventListener('click', () => {
		stop();
		set(next(state));
	});
	bPlay.addEventListener('click', () => {
		if (timer !== undefined) {
			stop();
			return;
		}
		set(playFrom(state));
		bPlay.textContent = L.pause;
		bPlay.setAttribute('aria-pressed', 'true');
		timer = setInterval(() => {
			const t = tick(state);
			set(t.state);
			if (t.done) stop();
		}, dwell);
	});
	failBox.addEventListener('change', () => set(setFail(state, failBox.checked), false));
	bPlay.setAttribute('aria-pressed', 'false');
	render(false, false);

	return {
		state: () => state,
		go(i) {
			stop();
			set(go(state, i), false);
		},
		setFail(f) {
			set(setFail(state, f), false);
		},
		destroy() {
			stop();
			root.textContent = '';
		},
	};
}
