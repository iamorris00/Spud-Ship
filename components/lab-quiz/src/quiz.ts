// DOM layer of the lab quiz: one question at a time or all at once, immediate feedback with the
// `why`, a score at the end and a retry. Options are buttons (not radios) so arrow keys never
// commit an answer by accident.
import { type QuizItem, fill, scoreQuiz } from './core.ts';

export interface QuizLabels {
	modeLabel: string;
	modeOne: string;
	modeAll: string;
	/** {n}, {total} */
	progress: string;
	correct: string;
	incorrect: string;
	/** {answer} */
	answerIs: string;
	yourAnswer: string;
	rightAnswer: string;
	next: string;
	finish: string;
	/** {correct}, {total} */
	score: string;
	/** {n} */
	remaining: string;
	retry: string;
}

export type QuizMode = 'one' | 'all';

export interface QuizOptions {
	mode?: QuizMode;
	labels?: Partial<QuizLabels>;
}

export interface QuizHandle {
	reset(): void;
	destroy(): void;
}

const DEFAULT_LABELS: QuizLabels = {
	modeLabel: 'Show',
	modeOne: 'One at a time',
	modeAll: 'All questions',
	progress: 'Question {n} of {total}',
	correct: 'Correct.',
	incorrect: 'Not quite.',
	answerIs: 'The answer is: {answer}.',
	yourAnswer: 'your answer',
	rightAnswer: 'correct answer',
	next: 'Next question',
	finish: 'See your score',
	score: 'You got {correct} of {total} right.',
	remaining: '{n} left to answer',
	retry: 'Try again',
};

let uid = 0;

function html<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string): HTMLElementTagNameMap[K] {
	const el = document.createElement(tag);
	if (cls) el.className = cls;
	if (text !== undefined) el.textContent = text;
	return el;
}

const LETTERS = 'ABCDEFGHIJ';

export function createLabQuiz(container: HTMLElement, items: QuizItem[], options: QuizOptions = {}): QuizHandle {
	const L = { ...DEFAULT_LABELS, ...options.labels };
	const id = `lq-${++uid}`;
	let mode: QuizMode = options.mode ?? 'one';
	let answers: Array<number | null> = items.map(() => null);
	let current = 0;
	let showScore = false;

	const root = html('div', 'lq');

	// ---- mode switch ----------------------------------------------------------------
	const bar = html('div', 'lq-bar');
	const modeGroup = html('div', 'lq-mode');
	modeGroup.setAttribute('role', 'group');
	modeGroup.setAttribute('aria-labelledby', `${id}-mode`);
	const modeLabel = html('span', 'lq-mode-label', L.modeLabel);
	modeLabel.id = `${id}-mode`;
	const btnOne = html('button', 'lq-mode-btn', L.modeOne);
	const btnAll = html('button', 'lq-mode-btn', L.modeAll);
	btnOne.type = btnAll.type = 'button';
	modeGroup.append(modeLabel, btnOne, btnAll);
	const status = html('span', 'lq-status');
	bar.append(modeGroup, status);
	root.append(bar);

	// ---- questions ------------------------------------------------------------------
	const list = html('ol', 'lq-list');
	const views = items.map((item, k) => {
		const li = html('li', 'lq-q');
		const qid = `${id}-q${k}`;
		li.setAttribute('aria-labelledby', qid);
		const progress = html('p', 'lq-progress', fill(L.progress, { n: k + 1, total: items.length }));
		const text = html('p', 'lq-text', item.q);
		text.id = qid;
		const opts = html('ul', 'lq-options');
		opts.setAttribute('aria-labelledby', qid);
		const buttons = item.options.map((label, o) => {
			const li2 = html('li');
			const b = html('button', 'lq-option');
			b.type = 'button';
			b.append(html('span', 'lq-letter', LETTERS[o] ?? String(o + 1)), html('span', 'lq-option-text', label), html('span', 'lq-mark'));
			b.addEventListener('click', () => answer(k, o));
			li2.append(b);
			opts.append(li2);
			return b;
		});
		const feedback = html('div', 'lq-feedback');
		feedback.setAttribute('role', 'status');
		const next = html('button', 'lq-next');
		next.type = 'button';
		next.hidden = true;
		next.addEventListener('click', () => advance(k));
		li.append(progress, text, opts, feedback, next);
		list.append(li);
		return { li, buttons, feedback, next };
	});
	root.append(list);

	// ---- score ---------------------------------------------------------------------
	const scoreBox = html('div', 'lq-score');
	scoreBox.tabIndex = -1;
	scoreBox.setAttribute('role', 'status');
	const scoreText = html('p', 'lq-score-text');
	const retry = html('button', 'lq-retry', L.retry);
	retry.type = 'button';
	retry.addEventListener('click', () => reset(true));
	scoreBox.append(scoreText, retry);
	root.append(scoreBox);

	function answer(k: number, o: number) {
		if (answers[k] !== null) return; // locked once answered; retry to start again
		answers[k] = o;
		if (mode === 'all' && scoreQuiz(items, answers).done) showScore = true;
		render();
	}

	function advance(k: number) {
		const s = scoreQuiz(items, answers);
		if (s.done) {
			showScore = true;
			render();
			scoreBox.focus();
			return;
		}
		// next unanswered question after k (wrapping)
		for (let step = 1; step <= items.length; step++) {
			const n = (k + step) % items.length;
			if (answers[n] === null) {
				current = n;
				break;
			}
		}
		render();
		views[current].buttons[0]?.focus();
	}

	function reset(focus: boolean) {
		answers = items.map(() => null);
		current = 0;
		showScore = false;
		render();
		if (focus) views[0]?.buttons[0]?.focus();
	}

	function setMode(m: QuizMode) {
		mode = m;
		const s = scoreQuiz(items, answers);
		if (m === 'one') {
			const firstOpen = answers.findIndex((a) => a === null);
			current = firstOpen >= 0 ? firstOpen : items.length - 1;
		}
		showScore = s.done;
		render();
	}
	btnOne.addEventListener('click', () => setMode('one'));
	btnAll.addEventListener('click', () => setMode('all'));

	function render() {
		const s = scoreQuiz(items, answers);
		btnOne.setAttribute('aria-pressed', String(mode === 'one'));
		btnAll.setAttribute('aria-pressed', String(mode === 'all'));
		root.dataset.mode = mode;
		status.textContent = mode === 'all' && !s.done ? fill(L.remaining, { n: items.length - s.answered }) : '';
		views.forEach((v, k) => {
			const item = items[k];
			const a = answers[k];
			v.li.hidden = mode === 'one' && (k !== current || showScore);
			v.buttons.forEach((b, o) => {
				const chosen = a === o;
				const right = a !== null && o === item.answer;
				b.classList.toggle('is-chosen', chosen);
				b.classList.toggle('is-right', right);
				b.classList.toggle('is-wrong', chosen && o !== item.answer);
				b.setAttribute('aria-disabled', String(a !== null));
				b.setAttribute('aria-pressed', String(chosen));
				const mark = b.querySelector('.lq-mark') as HTMLElement;
				const marks = [chosen ? L.yourAnswer : '', right ? L.rightAnswer : ''].filter(Boolean);
				mark.textContent = marks.join(' · ');
			});
			if (a === null) {
				v.feedback.replaceChildren();
				v.feedback.className = 'lq-feedback';
			} else {
				const ok = a === item.answer;
				v.feedback.className = `lq-feedback ${ok ? 'is-right' : 'is-wrong'}`;
				const verdict = html('strong', 'lq-verdict', ok ? L.correct : L.incorrect);
				const parts: Node[] = [verdict];
				if (!ok) parts.push(document.createTextNode(` ${fill(L.answerIs, { answer: item.options[item.answer] })}`));
				parts.push(html('span', 'lq-why', item.why));
				v.feedback.replaceChildren(...parts);
			}
			const last = s.answered === items.length;
			v.next.hidden = mode !== 'one' || a === null || showScore;
			v.next.textContent = last ? L.finish : L.next;
		});
		scoreBox.hidden = !showScore;
		scoreText.textContent = fill(L.score, { correct: s.correct, total: s.total });
		scoreBox.classList.toggle('is-perfect', s.correct === s.total);
	}

	container.replaceChildren(root);
	render();

	return {
		reset: () => reset(false),
		destroy: () => root.remove(),
	};
}
