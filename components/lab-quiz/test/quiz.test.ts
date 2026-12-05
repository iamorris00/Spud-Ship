// Contracts: the quiz scores only real answers against the 0-based `answer`; checklist ticks keep
// working when localStorage is missing, blocked or full.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { type KeyValueStore, checklistKey, createChecklistState, localizeQuiz, safeStorage, scoreQuiz } from '../src/core.ts';

test('quiz scoring counts correct answers by 0-based index and ignores unanswered or invalid ones', () => {
	const raw = [
		{ id: 'q1', q: { es: '¿?', en: '?' }, options: [{ es: 'a', en: 'a' }, { es: 'b', en: 'b' }, { es: 'c', en: 'c' }, { es: 'd', en: 'd' }], answer: 3, why: { es: 'x', en: 'x' } },
		{ id: 'q2', q: { es: '¿?', en: '?' }, options: [{ es: 'a', en: 'a' }, { es: 'b', en: 'b' }], answer: 1, why: { es: 'x', en: 'x' } },
		{ id: 'q3', q: { es: '¿?', en: '?' }, options: [{ es: 'a', en: 'a' }, { es: 'b', en: 'b' }], answer: 0, why: { es: 'y', en: 'y' } },
	];
	const items = localizeQuiz(raw, 'es');
	assert.equal(items[0].q, '¿?');

	assert.deepEqual(scoreQuiz(items, []), { correct: 0, answered: 0, total: 3, done: false });
	assert.deepEqual(scoreQuiz(items, [3, 0, null]), { correct: 1, answered: 2, total: 3, done: false });
	assert.deepEqual(scoreQuiz(items, [3, 1, 0]), { correct: 3, answered: 3, total: 3, done: true });
	assert.deepEqual(scoreQuiz(items, [0, 0, 1]), { correct: 0, answered: 3, total: 3, done: true });
	// out-of-range, negative and non-integer choices are not answers
	assert.deepEqual(scoreQuiz(items, [4, -1, 0.5]), { correct: 0, answered: 0, total: 3, done: false });

	// a 1-based answer (a common slip when writing quiz.yaml) is caught at build time
	assert.throws(() => localizeQuiz([{ ...raw[1], answer: 2 }], 'en'), /0-based index/);
	assert.throws(() => localizeQuiz([raw[0], raw[0]], 'en'), /duplicate id/);
});

test('checklist ticks survive a missing, blocked or full localStorage', () => {
	const ids = ['CODE-0', 'ENG-0', 'ENG-1'];

	// no storage at all, and a getter that throws (blocked cookies / sandboxed frame)
	assert.equal(safeStorage(() => undefined), null);
	assert.equal(
		safeStorage(() => {
			throw new DOMException('denied', 'SecurityError');
		}),
		null,
	);
	const memoryOnly = createChecklistState('0.1-first-tool', ids, null);
	memoryOnly.set('ENG-1', true);
	memoryOnly.set('NOPE-9', true);
	assert.deepEqual([...memoryOnly.checked], ['ENG-1'], 'ticks work in memory');
	assert.equal(memoryOnly.persisted, false);

	// a store that reads fine but refuses writes (quota): keeps working, reports not persisted
	const full: KeyValueStore = {
		getItem: () => 'not json',
		setItem: () => {
			throw new DOMException('full', 'QuotaExceededError');
		},
		removeItem: () => {},
	};
	const quota = createChecklistState('0.1-first-tool', ids, full);
	assert.doesNotThrow(() => quota.set('CODE-0', true));
	assert.deepEqual([...quota.checked], ['CODE-0']);
	assert.equal(quota.persisted, false);

	// a working store: ticks come back on the next visit, per lab
	const map = new Map<string, string>();
	const store: KeyValueStore = { getItem: (k) => map.get(k) ?? null, setItem: (k, v) => void map.set(k, v), removeItem: (k) => void map.delete(k) };
	assert.equal(safeStorage(() => store), store);
	const first = createChecklistState('0.1-first-tool', ids, store);
	first.set('ENG-0', true);
	first.set('AI-0', true);
	assert.ok(map.has(checklistKey('0.1-first-tool')));
	const again = createChecklistState('0.1-first-tool', ids, store);
	assert.deepEqual([...again.checked], ['ENG-0']);
	assert.equal(again.persisted, true);
	assert.equal(createChecklistState('0.2-standing-orders', ids, store).checked.size, 0, 'other labs start empty');
	again.clear();
	assert.equal(map.has(checklistKey('0.1-first-tool')), false);
});
