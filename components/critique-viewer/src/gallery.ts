// Gallery tag filter (client side). Markup contract:
//   [data-cv-filter="ENG"] toggle buttons with aria-pressed; [data-cv-card] items with data-tags="ENG CODE";
//   optional [data-cv-empty] shown when no card matches; optional [data-cv-clear] button.
import { filterByTags } from './core.ts';

export function mountGalleryFilter(root: HTMLElement): { selected(): string[] } {
	const buttons = [...root.querySelectorAll<HTMLButtonElement>('[data-cv-filter]')];
	const cards = [...root.querySelectorAll<HTMLElement>('[data-cv-card]')].map((el) => ({
		el,
		tags: (el.dataset.tags ?? '').split(/\s+/).filter(Boolean),
	}));
	const empty = root.querySelector<HTMLElement>('[data-cv-empty]');
	const clear = root.querySelector<HTMLButtonElement>('[data-cv-clear]');
	const selected = () => buttons.filter((b) => b.getAttribute('aria-pressed') === 'true').map((b) => b.dataset.cvFilter!);

	function apply() {
		const sel = selected();
		const visible = new Set(filterByTags(cards, sel));
		for (const c of cards) c.el.hidden = !visible.has(c);
		if (empty) empty.hidden = visible.size > 0;
		if (clear) clear.hidden = sel.length === 0;
	}

	for (const b of buttons) {
		b.addEventListener('click', () => {
			b.setAttribute('aria-pressed', String(b.getAttribute('aria-pressed') !== 'true'));
			apply();
		});
	}
	clear?.addEventListener('click', () => {
		for (const b of buttons) b.setAttribute('aria-pressed', 'false');
		apply();
	});
	apply();
	return { selected };
}
