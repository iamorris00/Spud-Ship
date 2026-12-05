// Forecast-fan slider for lab 5.1: turns the backtest data of one held-out well (fan_demo.json, written by
// assistant/src/spudship_assistant/forecast.py) into the time-series chart's contract for a chosen origin.
// The chart counts time in s, min or h, so one month is drawn as one "h": the lesson says so under the chart.
// Pure and DOM-free.
import type { ForecastFan, TimeSeriesJson } from '../../timeseries-chart/src/core.ts';

export interface FanData {
	well_id: string;
	/** "YYYY-MM" of month index 0. */
	first_month: string;
	months: number;
	/** Oil rate, bbl/d, per month index; null = month not published (never zero). */
	q: Array<number | null>;
	/** false = published but shut in (oil = 0 or under half the hours). */
	producing: Array<boolean | null>;
	origins: Array<{ T: number; methods: Record<string, { p10: number[]; p50: number[]; p90: number[] }> }>;
}

export interface FanView {
	json: TimeSeriesJson;
	fan: ForecastFan;
	/** "YYYY-MM" of the last month the model saw. */
	origin: string;
	/** Producing months of the next 12 that fell inside P10-P90, and how many producing months there were. */
	inside: number;
	scored: number;
}

export function monthLabel(first: string, offset: number): string {
	const [y, m] = first.split('-').map(Number);
	const k = y * 12 + (m - 1) + offset;
	return `${Math.floor(k / 12)}-${String((k % 12) + 1).padStart(2, '0')}`;
}

/** What the model saw (`history`) and what happened next (`held_out`), plus the fan for the chosen origin and method. */
export function fanView(data: FanData, originIdx: number, method: string, labels: { history: string; heldOut: string; unit: string }): FanView {
	const o = data.origins[originIdx];
	const m = o.methods[method];
	const t = Array.from({ length: data.months }, (_, i) => i);
	const fanT = Array.from({ length: m.p50.length }, (_, i) => o.T + 1 + i);
	const json: TimeSeriesJson = {
		well: { id: data.well_id, name: data.well_id },
		time: { label: 'Month', unit: 'h', values: t },
		channels: [
			{ id: 'history', label: labels.history, unit: labels.unit, values: data.q.map((v, i) => (i <= o.T ? v : null)) },
			{ id: 'held_out', label: labels.heldOut, unit: labels.unit, values: data.q.map((v, i) => (i > o.T ? v : null)) },
		],
	};
	let inside = 0;
	let scored = 0;
	fanT.forEach((ti, i) => {
		const v = data.q[ti];
		if (v === null || v === undefined || !data.producing[ti]) return;
		scored++;
		if (v >= m.p10[i] && v <= m.p90[i]) inside++;
	});
	return { json, fan: { channel: 'history', t: fanT, p10: m.p10, p50: m.p50, p90: m.p90 }, origin: monthLabel(data.first_month, o.T), inside, scored };
}
