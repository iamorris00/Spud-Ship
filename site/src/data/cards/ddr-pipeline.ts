// Lab 3.3 preview: from a daily drilling report PDF to a table of checked events. Strings: i18n `cards.ddrPipeline`.
import type { PipelineCard } from './index';

export const ddrPipeline: PipelineCard = {
	id: 'ddr-pipeline',
	key: 'ddrPipeline',
	layout: 'linear',
	// opens on the check against the source, the step that makes an event real
	defaultStage: 'checked',
	stages: ['pdf', 'text', 'events', 'checked', 'table'],
};
