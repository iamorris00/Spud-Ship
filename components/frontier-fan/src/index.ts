// Side-by-side forecast fans for the Frontier AI production page: the same well, the same history and the same origin,
// two methods. Built on the lab 5.1 fan view (components/sql-playground/src/fan.ts), so the JSON of each well is the
// lab 5.1 fan JSON with method keys "<method>_raw" and "<method>_cal". Pure and DOM-free.
import { fanView, type FanData, type FanView } from '../../sql-playground/src/fan.ts';

export type { FanData, FanView };

export interface FrontierFanData {
	/** One lab-5.1 fan file per well. `open_T` (optional) is the origin, as a month index, the page opens on. */
	wells: Array<FanData & { open_T?: number }>;
}

export type BandMode = 'raw' | 'cal';

export interface PanelView {
	method: string;
	view: FanView;
}

/** Index of the origin the page opens on: `open_T` when present and valid, otherwise the middle origin. */
export function openOrigin(well: FanData & { open_T?: number }): number {
	const i = well.origins.findIndex((o) => o.T === well.open_T);
	return i >= 0 ? i : Math.floor(well.origins.length / 2);
}

/** One fan per method (e.g. ['chronos', 'arps']) at the same origin, with the raw or the calibrated bands. */
export function compareView(
	well: FanData,
	originIdx: number,
	methods: string[],
	mode: BandMode,
	labels: { history: string; heldOut: string; unit: string },
): PanelView[] {
	return methods.map((m) => ({ method: m, view: fanView(well, originIdx, `${m}_${mode}`, labels) }));
}
