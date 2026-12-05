import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { fanView, fill, formatCell, monthLabel, runQuery, type FanData, type SqlDb } from '../src/index.ts';

const here = dirname(fileURLToPath(import.meta.url));
const site = join(here, '..', '..', '..', 'site');
const dbFile = join(site, 'public', 'data', 'anp-production', 'production.sqlite');

test('runQuery caps rows, counts all of them and keeps the last statement', () => {
	const db: SqlDb = { exec: () => [{ columns: ['a'], values: [[1], [2], [3]] }] };
	const r = runQuery(db, 'select 1', 2);
	assert.equal(r.total, 3);
	assert.equal(r.rows.length, 2);
	assert.deepEqual(r.columns, ['a']);
	assert.deepEqual(runQuery({ exec: () => [] }, 'create table t(x)').rows, []);
});

test('runQuery refuses an empty query and passes the database error through', () => {
	assert.throws(() => runQuery({ exec: () => [] }, '   '), /Empty/);
	const bad: SqlDb = { exec: () => { throw new Error('no such table: x'); } };
	assert.throws(() => runQuery(bad, 'select * from x'), /no such table: x/);
});

test('NULL is never shown as 0', () => {
	assert.equal(formatCell(null), null);
	assert.equal(formatCell(0), '0');
	assert.equal(formatCell(3.14159), '3.142');
	assert.equal(fill('{n} rows in {ms} ms', { n: 5, ms: 2 }), '5 rows in 2 ms');
});

test('fanView: history, held-out actuals, fan after the origin, coverage counts producing months only', () => {
	const q = [10, 9, 0, 8, null, 7, 6];
	const data: FanData = {
		well_id: 'W', first_month: '2019-11', months: 7, q, producing: [true, true, false, true, null, true, true],
		origins: [{ T: 1, methods: { arps: { p10: [7, 6, 5, 4, 3], p50: [8, 7, 6, 5, 4], p90: [9, 8, 7, 6, 5] } } }],
	};
	const v = fanView(data, 0, 'arps', { history: 'h', heldOut: 'a', unit: 'bbl/d' });
	assert.deepEqual(v.json.channels[0].values, [10, 9, null, null, null, null, null]);
	assert.deepEqual(v.json.channels[1].values, [null, null, 0, 8, null, 7, 6]);
	assert.deepEqual(v.fan.t, [2, 3, 4, 5, 6]);
	// month 2 is shut in and month 4 unpublished: not scored. 8 in [6,8]; 7 in [4,6]? no; 6 in [3,5]? no.
	assert.equal(v.scored, 3);
	assert.equal(v.inside, 1);
	assert.equal(v.origin, '2019-12');
	assert.equal(monthLabel('2019-11', 3), '2020-02');
});

// Real database + real sql.js, when both are present (sql.js lives in site/node_modules).
test('the lesson queries run on the real database', { skip: !existsSync(dbFile) || !existsSync(join(site, 'node_modules', 'sql.js')) }, async () => {
	const require = createRequire(join(site, 'package.json'));
	const initSqlJs = require('sql.js');
	const SQL = await initSqlJs();
	const db = new SQL.Database(new Uint8Array(readFileSync(dbFile)));
	const total = runQuery(db, 'SELECT ROUND(SUM(oil_bbl)) FROM monthly').rows[0][0] as number;
	const naive = runQuery(db, 'SELECT ROUND(SUM(m.oil_bbl)) FROM monthly m JOIN contracts c ON c.well_id = m.well_id').rows[0][0] as number;
	const fixed = runQuery(
		db,
		'SELECT ROUND(SUM(m.oil_bbl)) FROM monthly m JOIN contracts c ON c.well_id = m.well_id AND m.period BETWEEN c.first_month AND c.last_month',
	).rows[0][0] as number;
	assert.ok(naive > total, 'joining on well_id alone double-counts wells with two contracts');
	assert.equal(fixed, total);
	assert.equal(runQuery(db, 'SELECT COUNT(*) FROM wells').rows[0][0], 100);
});
