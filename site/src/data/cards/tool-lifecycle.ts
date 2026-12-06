// Lab 7.2, step 2: the tool lifecycle, the course's own arc from spec to retirement. Strings: i18n `cards.toolLifecycle`.
import type { PipelineCard } from './index';

export const toolLifecycle: PipelineCard = {
	id: 'tool-lifecycle',
	key: 'toolLifecycle',
	layout: 'linear',
	// opens on Retire, the stage lab 7.2 is about
	defaultStage: 'retire',
	stages: ['spec', 'build', 'test', 'deploy', 'monitor', 'handover', 'retire'],
};
