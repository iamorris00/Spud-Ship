// Lab 5.3, step 2: from tests to a drift check on every uploaded well, with the verdict on a real
// out-of-domain well (Utah FORGE 16A against a 12-well FORCE 2020 domain). Strings: i18n `cards.shipPipeline`.
// Numbers: assistant test suite, a build of assistant/Dockerfile, audit_image.py, the limits in
// assistant/src/spudship_assistant/api.py, and site/scripts/lab5_3_drift_numbers.py (seed 42).
import type { PipelineCard } from './index';

export const shipPipeline: PipelineCard = {
	id: 'ship-pipeline',
	key: 'shipPipeline',
	layout: 'linear',
	stages: ['tests', 'build', 'audit', 'deploy', 'health', 'drift'],
	// opens on the drift check, the stage the verdict comes from
	defaultStage: 'drift',
	verdict: 'refused',
};
