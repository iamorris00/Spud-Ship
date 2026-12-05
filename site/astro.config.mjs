// @ts-check
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

const readJson = (p) => JSON.parse(readFileSync(fileURLToPath(new URL(p, import.meta.url)), 'utf8'));
const es = readJson('../i18n/es.json');
const en = readJson('../i18n/en.json');

// Sidebar: one group per module (PROGRAM.md §0), labels from /i18n.
const sidebar = Object.keys(es.modules).map((id) => ({
	label: `${es.site.module} ${id} · ${es.modules[id].stage}`,
	translations: { en: `${en.site.module} ${id} · ${en.modules[id].stage}` },
	collapsed: id !== '0',
	items: [{ autogenerate: { directory: `m${id}` } }],
}));

export default defineConfig({
	output: 'static',
	integrations: [
		starlight({
			title: 'Spud & Ship',
			description: es.site.description,
			defaultLocale: 'root',
			locales: {
				root: { label: 'Español', lang: 'es' },
				en: { label: 'English', lang: 'en' },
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
