// Runs every explainer's tests. The site's `npm test` globs components/*/test/*.test.ts, which reaches this
// file; inside this folder run `node --test */test/*.test.ts` instead.
import '../context-pit/test/core.test.ts';
import '../tool-call/test/core.test.ts';
import '../gr-tree/test/core.test.ts';
import '../retrieval-map/test/core.test.ts';
import '../grounding-check/test/core.test.ts';
