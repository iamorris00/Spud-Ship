// Lab 7.1, step 2: ask the regulations and check the answer. Strings: i18n `cards.rag`.
import type { PipelineCard } from './index';

export const rag: PipelineCard = {
	id: 'rag',
	key: 'rag',
	layout: 'linear',
	stages: ['chunk', 'index', 'retrieve', 'answer', 'grounded'],
};
