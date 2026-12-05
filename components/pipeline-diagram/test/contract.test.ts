// Contracts: arrow keys walk the stages in drawing order (loop wraps, linear stops at the ends),
// and Play / Pause is a small state machine that plays one pass and hands control back on any selection.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { type PlayEvent, type PlayState, initialState, navigate, reduce, tabStop } from '../src/core.ts';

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
