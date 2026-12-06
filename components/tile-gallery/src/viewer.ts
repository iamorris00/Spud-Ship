// Browser behaviour: choose which query's panel is shown. Without this script every panel is visible, stacked.
import { nextTab } from './core.ts';

export function mountTileGallery(root: HTMLElement): void {
	const tabs = [...root.querySelectorAll<HTMLElement>('[data-tg-tab]')];
	const panels = [...root.querySelectorAll<HTMLElement>('[data-tg-panel]')];
	if (!tabs.length || tabs.length !== panels.length) return;
	const select = (i: number, focus = false) => {
		tabs.forEach((t, k) => {
			t.setAttribute('aria-selected', String(k === i));
			t.tabIndex = k === i ? 0 : -1;
		});
		panels.forEach((p, k) => (p.hidden = k !== i));
		if (focus) tabs[i].focus();
	};
	tabs.forEach((t, i) => {
		t.addEventListener('click', () => select(i));
		t.addEventListener('keydown', (e) => {
			const next = nextTab(e.key, i, tabs.length);
			if (next === null) return;
			e.preventDefault();
			select(next, true);
		});
	});
	select(0);
}
