// Contracts: arrow keys walk the stages in drawing order (loop wraps, linear stops at the ends),
// and Play / Pause is a small state machine that plays one pass and hands control back on any selection.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
	type PipelineSpec,
	type PlayEvent,
	type PlayState,
	defaultIndex,
	initialState,
	navigate,
	reduce,
	resolveVerdict,
	tabStop,
} from '../src/core.ts';

test('keyboard navigation order: loop wraps, linear stops at the ends', () => {
	const walk = (keys: string[], layout: 'loop' | 'linear', n: number, from = -1) => {
		const seen: number[] = [];
		let i = from;
		for (const k of keys) {
			const next = navigate(k, i, n, layout);
			if (next !== null) i = next;
			seen.push(i);
		}
		return seen;
	};
	// agent loop: Read → Plan → Act → Check → Read ...
	assert.deepEqual(walk(['ArrowRight', 'ArrowRight', 'ArrowRight', 'ArrowRight', 'ArrowRight'], 'loop', 4), [0, 1, 2, 3, 0]);
	assert.deepEqual(walk(['ArrowLeft', 'ArrowLeft', 'ArrowUp', 'ArrowDown'], 'loop', 4, 0), [3, 2, 1, 2]);
	assert.equal(navigate('ArrowLeft', -1, 4, 'loop'), 3, 'previous with nothing selected goes to the last stage');
	// linear: never wraps
	assert.deepEqual(walk(['ArrowDown', 'ArrowRight', 'ArrowRight', 'ArrowRight', 'ArrowRight', 'ArrowRight'], 'linear', 5), [0, 1, 2, 3, 4, 4]);
	assert.deepEqual(walk(['ArrowUp', 'ArrowLeft'], 'linear', 5, 0), [0, 0]);
	assert.deepEqual(walk(['End', 'Home'], 'linear', 5, 2), [4, 0]);
	// keys that are not navigation keys are left to the browser (Tab, Enter, Space, letters)
	for (const k of ['Tab', 'Enter', ' ', 'a', 'PageDown']) assert.equal(navigate(k, 1, 4, 'loop'), null);
	assert.equal(navigate('ArrowRight', -1, 0, 'loop'), null, 'no stages, no navigation');
	// roving tabindex: exactly one stage is in the Tab order
	assert.equal(tabStop(-1, 4), 0);
	assert.equal(tabStop(2, 4), 2);
});

test('play / pause state machine', () => {
	const run = (events: PlayEvent[], start: PlayState = initialState(4)) => {
		const trail: string[] = [];
		let s = start;
		for (const e of events) {
			s = reduce(s, e);
			trail.push(`${s.mode}:${s.index}`);
		}
		return { s, trail };
	};

	// one full pass, then stop on the last stage (no endless loop)
	const pass = run([{ type: 'play' }, { type: 'tick' }, { type: 'tick' }, { type: 'tick' }, { type: 'tick' }, { type: 'tick' }]);
	assert.deepEqual(pass.trail, ['playing:0', 'playing:1', 'playing:2', 'playing:3', 'stopped:3', 'stopped:3']);
	// Play again after the end restarts from the first stage
	assert.equal(reduce(pass.s, { type: 'play' }).index, 0);

	// pause holds the stage, ticks are ignored while paused, play resumes from the same stage
	const paused = run([{ type: 'play' }, { type: 'tick' }, { type: 'pause' }, { type: 'tick' }, { type: 'play' }, { type: 'tick' }]);
	assert.deepEqual(paused.trail, ['playing:0', 'playing:1', 'paused:1', 'paused:1', 'playing:1', 'playing:2']);

	// toggle = the single Play/Pause button
	const toggled = run([{ type: 'toggle' }, { type: 'toggle' }, { type: 'toggle' }]);
	assert.deepEqual(toggled.trail, ['playing:0', 'paused:0', 'playing:0']);

	// selecting a stage takes over: playback stops; Play then starts from that stage
	const taken = run([{ type: 'play' }, { type: 'tick' }, { type: 'select', index: 2 }, { type: 'tick' }, { type: 'play' }, { type: 'tick' }]);
	assert.deepEqual(taken.trail, ['playing:0', 'playing:1', 'stopped:2', 'stopped:2', 'playing:2', 'playing:3']);

	// clear (Esc) drops the selection; out-of-range selections are clamped; no-ops keep identity
	assert.deepEqual(run([{ type: 'select', index: 1 }, { type: 'clear' }]).trail, ['stopped:1', 'stopped:-1']);
	assert.equal(reduce(initialState(4), { type: 'select', index: 9 }).index, 3);
	const idle = initialState(4);
	assert.equal(reduce(idle, { type: 'pause' }), idle);
	assert.equal(reduce(idle, { type: 'tick' }), idle);
	assert.equal(reduce(initialState(0), { type: 'play' }).mode, 'stopped', 'nothing to play');
});

const stages = ['tests', 'build', 'audit', 'deploy', 'health', 'drift'].map((id) => ({ id, title: id, body: id }));

test('default stage: the diagram opens with that stage selected, so the panel is never empty', () => {
	const spec: PipelineSpec = { id: 'ship', layout: 'linear', stages, defaultStage: 'drift' };
	assert.equal(defaultIndex(spec), 5);
	const s = initialState(stages.length, defaultIndex(spec));
	assert.deepEqual(s, { mode: 'stopped', index: 5, n: 6 });
	assert.equal(tabStop(s.index, s.n), 5, 'the default stage is the one in the Tab order');
	// Play from the last stage restarts at the first; from a middle stage it starts there
	assert.equal(reduce(s, { type: 'play' }).index, 0);
	assert.equal(reduce(initialState(6, 2), { type: 'play' }).index, 2);
	// while only the default is shown, Play runs the whole pipeline: restart starts at stage 1
	assert.equal(reduce(initialState(6, 2), { type: 'play', restart: true }).index, 0);
	assert.equal(reduce(initialState(6, 2), { type: 'toggle', restart: true }).index, 0);
	const pausedAt3 = { mode: 'paused' as const, index: 3, n: 6 };
	assert.equal(reduce(pausedAt3, { type: 'play', restart: true }).index, 3, 'resume ignores restart');
	// Esc still clears it (the hint comes back)
	assert.equal(reduce(s, { type: 'clear' }).index, -1);
	// absent or unknown ids: nothing selected, exactly as before
	assert.equal(defaultIndex({ stages }), -1);
	assert.equal(defaultIndex({ stages, defaultStage: 'nope' }), -1);
	assert.deepEqual(initialState(6), { mode: 'stopped', index: -1, n: 6 });
	for (const bad of [-1, 6, 2.5, Number.NaN]) assert.equal(initialState(6, bad).index, -1, `index ${bad}`);
});

test('verdict footer: drawn only for a known status with text', () => {
	const v = { status: 'refused' as const, text: 'FORGE 16A: 0 of 13 curves match the domain.' };
	assert.deepEqual(resolveVerdict({ verdict: v }), v);
	assert.equal(resolveVerdict({ verdict: { status: 'pass', text: 'ok', badge: 'Aprobado', title: 'Veredicto' } })?.badge, 'Aprobado');
	assert.equal(resolveVerdict({}), null, 'no verdict, no footer (existing cards unchanged)');
	assert.equal(resolveVerdict({ verdict: { status: 'fail', text: '   ' } }), null);
	assert.equal(resolveVerdict({ verdict: { status: 'maybe' as never, text: 'x' } }), null);
});
