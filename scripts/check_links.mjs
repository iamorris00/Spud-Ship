#!/usr/bin/env node
// Link check for the built site (no dependencies).
// Every internal href/src in site/dist/**/*.html must start with the deploy base and resolve to a
// file in dist (a directory resolves to its index.html). Exit 1 on any failure.
// Usage: node scripts/check_links.mjs [distDir] [base]   (defaults: site/dist, /Spud-Ship/)
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, posix, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const repo = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const dist = resolve(process.argv[2] ?? join(repo, 'site', 'dist'));
const base = (process.argv[3] ?? '/Spud-Ship/').replace(/\/?$/, '/');

if (!existsSync(dist)) {
	console.error(`check_links: ${dist} not found. Run "npm run build" in site/ first.`);
	process.exit(1);
}

const pages = [];
(function walk(dir) {
	for (const name of readdirSync(dir)) {
		const p = join(dir, name);
		if (statSync(p).isDirectory()) walk(p);
		else if (name.endsWith('.html')) pages.push(p);
	}
})(dist);

// href/src attributes, plus srcset candidates
const ATTR = /\s(?:href|src)\s*=\s*(?:"([^"]*)"|'([^']*)')/gi;
const SRCSET = /\ssrcset\s*=\s*(?:"([^"]*)"|'([^']*)')/gi;
const EXTERNAL = /^(?:[a-z][a-z0-9+.-]*:|\/\/)/i; // http:, https:, mailto:, data:, javascript:, //cdn

function resolvesInDist(urlPath) {
	let rel;
	try {
		rel = decodeURIComponent(urlPath.slice(base.length));
	} catch {
		return false;
	}
	const file = join(dist, ...rel.split('/').filter(Boolean));
	if (!file.startsWith(dist)) return false;
	if (!existsSync(file)) return false;
	return statSync(file).isFile() || existsSync(join(file, 'index.html'));
}

let checked = 0;
const failures = [];
for (const page of pages) {
	const html = readFileSync(page, 'utf8');
	const pageUrl = base + relative(dist, page).split(sep).join('/');
	const refs = [];
	for (const m of html.matchAll(ATTR)) refs.push(m[1] ?? m[2]);
	for (const m of html.matchAll(SRCSET)) for (const part of (m[1] ?? m[2]).split(',')) refs.push(part.trim().split(/\s+/)[0]);
	for (const raw of refs) {
		const ref = (raw ?? '').trim().replace(/&amp;/g, '&');
		if (!ref || ref.startsWith('#') || EXTERNAL.test(ref)) continue;
		const path = ref.split(/[?#]/)[0];
		if (!path) continue;
		checked++;
		// relative refs are resolved against the page, then must still land under the base
		const abs = path.startsWith('/') ? path : posix.join(posix.dirname(pageUrl), path);
		if (!abs.startsWith(base)) {
			failures.push(`${pageUrl}: "${ref}" does not start with ${base}`);
		} else if (!resolvesInDist(abs)) {
			failures.push(`${pageUrl}: "${ref}" has no file in dist`);
		}
	}
}

for (const f of failures.slice(0, 50)) console.error(`FAIL ${f}`);
if (failures.length > 50) console.error(`... and ${failures.length - 50} more`);
console.log(`check_links: ${pages.length} pages, ${checked} internal links checked, ${failures.length} failures (base ${base})`);
process.exit(failures.length ? 1 : 0);
