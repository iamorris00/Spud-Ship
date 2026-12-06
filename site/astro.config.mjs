// @ts-check
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

const readJson = (p) => JSON.parse(readFileSync(fileURLToPath(new URL(p, import.meta.url)), 'utf8'));
const es = readJson('../i18n/es.json');
const en = readJson('../i18n/en.json');

// Sidebar: one group per module (PROGRAM.md §0), labels from /i18n. English is the root locale.
const sidebar = Object.keys(en.modules).map((id) => ({
	label: `${en.site.module} ${id} · ${en.modules[id].stage}`,
	translations: { es: `${es.site.module} ${id} · ${es.modules[id].stage}` },
	collapsed: id !== '0',
	items: [{ autogenerate: { directory: `m${id}` } }],
}));
// After the modules: "How the AI works" (five interactive explainers, src/content/docs/how-ai-works/).
sidebar.push({
	label: en.ai.sidebar,
	translations: { es: es.ai.sidebar },
	collapsed: true,
	items: [{ autogenerate: { directory: 'how-ai-works' } }],
});
// Then "Frontier AI in the oilfield": one page per field, each with a demo of how a current technique behaves.
sidebar.push({
	label: en.frontier.sidebar,
	translations: { es: es.frontier.sidebar },
	collapsed: true,
	items: [{ autogenerate: { directory: 'frontier' } }],
});
// Then the Critique Gallery (site/src/pages/critiques/, one critique per lab).
sidebar.push({ label: en.critique.sidebar, translations: { es: es.critique.sidebar }, link: '/critiques/' });
// Before everything: the front door (site/src/content/docs/start.mdx).
sidebar.unshift({ label: en.start.sidebar, translations: { es: es.start.sidebar }, link: '/start/' });

export default defineConfig({
	// GitHub Pages project site: https://iamorris00.github.io/Spud-Ship/
	site: 'https://iamorris00.github.io',
	base: '/Spud-Ship',
	output: 'static',
	integrations: [
		starlight({
			title: 'Spud & Ship',
			description: en.site.description,
			defaultLocale: 'root',
			locales: {
				root: { label: 'English', lang: 'en' },
				es: { label: 'Español', lang: 'es' },
			},
			sidebar,
			customCss: ['./src/styles/theme.css'],
			components: {
				PageTitle: './src/components/PageTitle.astro',
			},
			lastUpdated: false,
		}),
	],
	vite: {
		// Shared components and strings live outside site/ (../components, ../i18n).
		server: { fs: { allow: ['..'] } },
	},
});
