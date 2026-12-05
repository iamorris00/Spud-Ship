// DOM layer of the oilfield checklist (step 5): four groups CODE / ENG / STAT / AI with tag chips,
// tick boxes saved per lab in localStorage when the browser allows it, in memory otherwise.
import { type ChecklistGroup, type KeyValueStore, type Tag, createChecklistState, fill, safeStorage } from './core.ts';

export interface ChecklistLabels {
	/** {n}, {total} */
	progress: string;
	clear: string;
	saved: string;
	notSaved: string;
}

export interface ChecklistOptions {
	/** Lab id or folder, used as the storage key. */
	lab: string;
	/** Name and question per tag (from /i18n `tags`). */
	tags: Record<Tag, { name: string; question: string }>;
	labels?: Partial<ChecklistLabels>;
	/** Defaults to window.localStorage, when it can be used. Pass null to keep ticks in memory only. */
	storage?: KeyValueStore | null;
}

export interface ChecklistHandle {
	destroy(): void;
}

const DEFAULT_LABELS: ChecklistLabels = {
	progress: '{n} of {total} checked',
	clear: 'Clear ticks',
	saved: 'Ticks are saved in this browser only.',
	notSaved: 'This browser is not saving your ticks: they last until you leave the page.',
};

let uid = 0;

function html<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string): HTMLElementTagNameMap[K] {
	const el = document.createElement(tag);
	if (cls) el.className = cls;
	if (text !== undefined) el.textContent = text;
	return el;
}

export function createLabChecklist(container: HTMLElement, groups: ChecklistGroup[], options: ChecklistOptions): ChecklistHandle {
	const L = { ...DEFAULT_LABELS, ...options.labels };
	const id = `lc-${++uid}`;
	const store = options.storage !== undefined ? options.storage : safeStorage(() => window.localStorage);
	const ids = groups.flatMap((g) => g.items.map((i) => i.id));
	const state = createChecklistState(options.lab, ids, store);

	const root = html('div', 'lc');
	const bar = html('div', 'lc-bar');
	const progress = html('span', 'lc-progress');
	progress.setAttribute('aria-live', 'polite');
	const clear = html('button', 'lc-clear', L.clear);
	clear.type = 'button';
	bar.append(progress, clear);
	root.append(bar);

	const boxes: HTMLInputElement[] = [];
	const sections = html('div', 'lc-groups');
	for (const group of groups) {
		const section = html('section', 'lc-group');
		section.dataset.tag = group.tag;
		const headId = `${id}-${group.tag}`;
		section.setAttribute('aria-labelledby', headId);
		const chip = html('div', 'lc-chip');
		chip.id = headId;
		const tag = options.tags[group.tag];
		chip.append(html('span', 'lc-chip-code', group.tag), html('span', 'lc-chip-name', tag?.name ?? group.tag));
		if (tag?.question) chip.append(html('span', 'lc-chip-q', tag.question));
		const ul = html('ul', 'lc-items');
		for (const item of group.items) {
			const li = html('li', 'lc-item');
			const label = html('label', 'lc-label');
			const box = html('input', 'lc-box');
			box.type = 'checkbox';
			box.value = item.id;
			box.checked = state.checked.has(item.id);
			box.addEventListener('change', () => {
				state.set(item.id, box.checked);
				update();
			});
			boxes.push(box);
			label.append(box, html('span', 'lc-text', item.text));
			li.append(label);
			ul.append(li);
		}
		section.append(chip, ul);
		sections.append(section);
	}
	root.append(sections);
	const note = html('p', 'lc-note');
	root.append(note);

	function update() {
		const n = state.checked.size;
		progress.textContent = fill(L.progress, { n, total: ids.length });
		clear.disabled = n === 0;
		note.textContent = state.persisted ? L.saved : L.notSaved;
		note.classList.toggle('is-warning', !state.persisted);
		for (const b of boxes) b.closest('.lc-item')?.classList.toggle('is-checked', b.checked);
	}
	clear.addEventListener('click', () => {
		state.clear();
		for (const b of boxes) b.checked = false;
		update();
		boxes[0]?.focus();
	});

	container.replaceChildren(root);
	update();
	return { destroy: () => root.remove() };
}
