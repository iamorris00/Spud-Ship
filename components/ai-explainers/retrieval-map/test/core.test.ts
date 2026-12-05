// Retrieval map: the browser tokenizer reproduces the offline TF-IDF (so typed questions land in the same space),
// and every preset question pulls in a rule from the wrong jurisdiction unless the search is filtered.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, statSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { cosine, project, search, tokenize, validateModel, vectorize, type RetrievalModel } from '../src/core.ts';

const rel = (p: string) => fileURLToPath(new URL(p, import.meta.url));
const load = (lang: 'en' | 'es') => {
	const file = rel(`../../../../site/public/data/ai/retrieval_${lang}.json`);
	const strings = JSON.parse(readFileSync(rel(`../../../../i18n/${lang}.json`), 'utf8')).ai.retrieval;
	return { file, model: JSON.parse(readFileSync(file, 'utf8')) as RetrievalModel, strings };
};

test('tokenizer: accents folded, stopwords and short words dropped, plurals stripped, numbers kept', () => {
	assert.deepEqual(tokenize('The cement plugs shall be 50 m long', 'en'), ['cement', 'plug', '50', 'long']);
	assert.deepEqual(tokenize('Los tapones de cemento deben medir 30 metros', 'es'), ['tapon', 'cemento', 'medir', '30', 'metro']);
	assert.deepEqual(tokenize('Presión', 'es'), ['presion']);
});

for (const lang of ['en', 'es'] as const) {
	test(`${lang}: model contract, size, and the browser vectors match the offline ones`, () => {
		const { file, model, strings } = load(lang);
		assert.ok(statSync(file).size < 300 * 1024);
		assert.ok(validateModel(model));
		assert.equal(model.chunks.length, 60);
		assert.deepEqual(
			model.chunks.map((c) => c.id),
			Object.keys(strings.chunks),
			'one point per chunk in i18n, same order',
		);
		for (const c of model.chunks) {
			const v = vectorize(strings.chunks[c.id], model);
			assert.ok(Math.abs(cosine(v, c.v) - 1) < 1e-3, `${c.id}: i18n text changed? rerun site/scripts/ai_retrieval_map.py`);
			const [x, y] = project(v, model);
			assert.ok(Math.abs(x - c.x) < 0.01 && Math.abs(y - c.y) < 0.01, `${c.id}: map position`);
		}
	});

	test(`${lang}: each preset question retrieves a wrong-jurisdiction rule; the filter removes it`, () => {
		const { model, strings } = load(lang);
		assert.deepEqual(model.questions, Object.keys(strings.questions));
		for (const q of model.questions) {
			const all = search(model, strings.questions[q]);
			assert.equal(all.hits.length, model.top_k);
			assert.ok(all.hits.some((h) => h.jurisdiction !== model.home), `${q} should show the trap`);
			const home = search(model, strings.questions[q], { only: model.home });
			assert.ok(home.hits.length > 0 && home.hits.every((h) => h.jurisdiction === model.home));
		}
		assert.equal(search(model, 'zzz qqq').empty, true, 'no known word: nothing retrieved');
	});
}
