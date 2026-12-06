// Lab 0.1, step 2: the agent loop. Strings: i18n `cards.agentLoop`.
import type { PipelineCard } from './index';

export const agentLoop: PipelineCard = {
	id: 'agent-loop',
	key: 'agentLoop',
	layout: 'loop',
	// opens on Check: the step agents skip most (the card's caption)
	defaultStage: 'check',
	stages: ['read', 'plan', 'act', 'check'],
	edges: [
		{ from: 'read', to: 'plan' },
		{ from: 'plan', to: 'act' },
		{ from: 'act', to: 'check' },
		{ from: 'check', to: 'read', label: 'return' },
	],
};
