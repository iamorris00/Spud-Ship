// Tool call: step navigation, what each side sees, and the failed run that is reported as clean.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { go, initial, next, playFrom, prev, setFail, STEPS, tick, transcript, type StepId, type StepStrings } from '../src/core.ts';

const i18n = (lang: string) =>
	JSON.parse(readFileSync(fileURLToPath(new URL(`../../../../i18n/${lang}.json`, import.meta.url)), 'utf8')).ai.toolCall.steps as Record<StepId, StepStrings>;

test('every step has its strings in both languages', () => {
	for (const lang of ['en', 'es']) {
		const s = i18n(lang);
		for (const d of STEPS) {
			assert.ok(s[d.id]?.caption, `${lang}: ${d.id}.caption`);
			assert.ok(s[d.id].agent, `${lang}: ${d.id}.agent`);
		}
		assert.ok(s.answer.failVerdict && s.result.failAgent, `${lang}: failed-run strings`);
	}
});

test('navigation stays inside the steps; play restarts from the end', () => {
	let s = initial();
	assert.equal(prev(s).index, 0);
	for (let i = 0; i < 20; i++) s = next(s);
	assert.equal(s.index, STEPS.length - 1);
	assert.equal(playFrom(s).index, 0);
	assert.equal(go(s, -3).index, 0);
	const t = tick(go(s, STEPS.length - 2));
	assert.equal(t.done, true);
	assert.equal(STEPS.find((d) => d.id === 'call')!.packet!.to, 'server', 'the call goes to the MCP server, not to you');
});

test('the agent sees the raw tool result; you see a folded line', () => {
	const strings = i18n('en');
	const atResult = go(initial(), STEPS.findIndex((d) => d.id === 'result'));
	const tr = transcript(atResult, strings);
	const agentText = tr.agent.map((a) => a.text).join('\n');
	const youText = tr.you.map((y) => y.text).join('\n');
	assert.match(agentText, /"findings"/);
	assert.doesNotMatch(youText, /"findings"/);
	assert.ok(agentText.length > 3 * youText.length);
});

test('a failed tool with a clean report is flagged as a claim with no evidence', () => {
	const strings = i18n('en');
	const end = go(initial(), STEPS.length - 1);
	const ok = transcript(end, strings);
	assert.equal(ok.verdict, undefined);
	assert.ok(ok.you.every((y) => !y.flagged));
	assert.ok(!ok.you.some((y) => y.kind === 'status'), 'the working status is gone once the answer arrives');

	const bad = transcript(setFail(end, true), strings);
	assert.match(bad.agent.map((a) => a.text).join('\n'), /"error"/);
	const answer = bad.you.find((y) => y.step === 'answer')!;
	assert.equal(answer.flagged, true);
	assert.ok(bad.verdict);
});
