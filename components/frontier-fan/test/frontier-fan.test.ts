import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { compareView, openOrigin, type FrontierFanData } from '../src/index.ts';

const labels = { history: 'h', heldOut: 'o', unit: 'bbl/d' };
const band = (lo: number, mid: number, hi: number) => ({ p10: Array(12).fill(lo), p50: Array(12).fill(mid), p90: Array(12).fill(hi) });
const well = {
	well_id: 'W',
	first_month: '2010-01',
	months: 30,
	q: Array.from({ length: 30 }, (_, i) => (i === 20 ? 0 : 10)),
	producing: Array.from({ length: 30 }, (_, i) => i !== 20),
	open_T: 14,
	origins: [8, 11, 14].map((T) => ({
		T,
		methods: { chronos_raw: band(11, 12, 13), chronos_cal: band(5, 10, 15), arps_raw: band(20, 25, 30), arps_cal: band(15, 25, 35) },
	})),
};

test('openOrigin uses open_T, falls back to the middle origin', () => {
	assert.equal(openOrigin(well), 2);
	assert.equal(openOrigin({ ...well, open_T: undefined }), 1);
	assert.equal(openOrigin({ ...well, open_T: 99 }), 1);
});

test('compareView gives one fan per method at the same origin', () => {
	const v = compareView(well, 0, ['chronos', 'arps'], 'raw', labels);
	assert.deepEqual(v.map((p) => p.method), ['chronos', 'arps']);
	assert.equal(v[0].view.origin, v[1].view.origin);
	assert.equal(v[0].view.origin, '2010-09');
	assert.deepEqual(v[0].view.fan.p50, Array(12).fill(12));
	assert.deepEqual(v[1].view.fan.p50, Array(12).fill(25));
});

test('calibrated bands are chosen by mode and the shut-in month is not scored', () => {
	const raw = compareView(well, 1, ['chronos'], 'raw', labels)[0].view; // origin T=11: months 12..23, month 20 is shut in
	const cal = compareView(well, 1, ['chronos'], 'cal', labels)[0].view;
	assert.equal(raw.scored, 11);
	assert.equal(raw.inside, 0);
	assert.equal(cal.inside, 11);
	assert.deepEqual(cal.fan.p10, Array(12).fill(5));
});

test('the lesson data: every well opens on its chosen origin, both methods present, bands ordered', () => {
	const here = dirname(fileURLToPath(import.meta.url));
	const f = join(here, '..', '..', '..', 'site', 'public', 'data', 'frontier', 'production', 'demo.json');
	if (!existsSync(f)) return;
	const data = JSON.parse(readFileSync(f, 'utf8')) as FrontierFanData;
	assert.ok(data.wells.length >= 2);
	for (const w of data.wells) {
		assert.ok(w.origins.some((o) => o.T === w.open_T), 'open_T is an origin');
		const i = openOrigin(w);
		for (const mode of ['raw', 'cal'] as const) {
			for (const p of compareView(w, i, ['chronos', 'arps'], mode, labels)) {
				assert.ok(p.view.scored > 0);
				p.view.fan.p10.forEach((lo, k) => assert.ok(lo <= p.view.fan.p50[k] && p.view.fan.p50[k] <= p.view.fan.p90[k]));
			}
		}
	}
});
