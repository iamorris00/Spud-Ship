// Pipeline-diagram cards: structure here, every visible string in /i18n/<lang>.json under `cards.<key>`.
import type { PipelineLayout, PipelineSpec, VerdictStatus } from '../../../../components/pipeline-diagram/src/core.ts';
import { t, type Lang, type Strings } from '../course';
import { agentLoop } from './agent-loop';
import { ddrPipeline } from './ddr-pipeline';
import { toolLifecycle } from './tool-lifecycle';
import { rag } from './rag';
import { shipPipeline } from './ship-pipeline';

export type CardKey = keyof Strings['cards'];

export interface PipelineCard {
	/** Stable id, used as the DOM id prefix. */
	id: string;
	/** Key under `cards` in the i18n files. */
	key: CardKey;
	layout: PipelineLayout;
	/** Stage ids, in order; each is a key under `cards.<key>.stages`. */
	stages: string[];
	/** Optional; `label` is a key under `cards.<key>.edges`. Defaults: consecutive stages (+ last → first for a loop). */
	edges?: Array<{ from: string; to: string; label?: string }>;
	/** Stage id selected when the card opens, so the detail panel is never empty. */
	defaultStage?: string;
	/** Verdict footer status; its strings are `cards.<key>.verdict.text` (+ optional `badge`, `title`). */
	verdict?: VerdictStatus;
}

export const CARDS = {
	'agent-loop': agentLoop,
	'ddr-pipeline': ddrPipeline,
	'tool-lifecycle': toolLifecycle,
	rag,
	'ship-pipeline': shipPipeline,
} satisfies Record<string, PipelineCard>;

export type CardId = keyof typeof CARDS;

interface CardStrings {
	title: string;
	caption?: string;
	edges?: Record<string, string>;
	stages: Record<string, { title: string; body: string; watch?: string; example?: string }>;
	verdict?: { text: string; badge?: string; title?: string };
}

/** The card's spec with strings resolved for `lang`. Throws at build time if a string is missing. */
export function resolveCard(id: CardId, lang: Lang, defaultStage?: string): { spec: PipelineSpec; title: string; caption?: string } {
	const card: PipelineCard = CARDS[id];
	const s = t(lang).cards[card.key] as CardStrings;
	const need = (v: string | undefined, what: string) => {
		if (!v) throw new Error(`i18n/${lang}.json: missing cards.${card.key}.${what}`);
		return v;
	};
	const spec: PipelineSpec = {
		id: card.id,
		layout: card.layout,
		stages: card.stages.map((sid) => {
			const st = s.stages[sid];
			return {
				id: sid,
				title: need(st?.title, `stages.${sid}.title`),
				body: need(st?.body, `stages.${sid}.body`),
				watch: st?.watch,
				example: st?.example,
			};
		}),
		edges: card.edges?.map((e) => ({
			from: e.from,
			to: e.to,
			label: e.label ? need(s.edges?.[e.label], `edges.${e.label}`) : undefined,
		})),
	};
	const open = defaultStage ?? card.defaultStage;
	if (open !== undefined) {
		if (!card.stages.includes(open)) throw new Error(`card ${card.id}: default stage ${open} is not one of its stages`);
		spec.defaultStage = open;
	}
	if (card.verdict) {
		spec.verdict = {
			status: card.verdict,
			text: need(s.verdict?.text, 'verdict.text'),
			badge: s.verdict?.badge,
			title: s.verdict?.title,
		};
	}
	return { spec, title: s.title, caption: s.caption };
}
