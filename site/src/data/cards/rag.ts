// Lab 7.1, step 2: ask the regulations and check the answer. Strings: i18n `cards.rag`.
import type { PipelineCard } from './index';

export const rag: PipelineCard = {
	id: 'rag',
	key: 'rag',
	layout: 'linear',
	// opens on the grounding check, the point of the card
	defaultStage: 'grounded',
	stages: ['chunk', 'index', 'retrieve', 'answer', 'grounded'],
};
