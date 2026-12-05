# Spud & Ship site (Astro + Starlight)

Needs Node ≥ 22.12 (Astro is pinned to 7.3.x; move to 7.4.x once the machine runs Node ≥ 22.23.4).

```bash
cd site && npm install
npm run dev      # http://localhost:4321  (English at /, Spanish at /es/)
npm run build    # static output in site/dist/
npm test         # log track viewer contract test (nulls are gaps)
```

- Lessons: `src/content/docs/` (English, root locale) and `src/content/docs/es/` (Spanish mirror, same file names). Module `N` lives in `mN/`, lab `N.k` in `mN/N-k.md`.
- Homepage well schematic: `src/components/WellboreMap.astro`; course structure in `src/data/course.ts`.
- Every visible string of a visual comes from `../i18n/en.json` and `../i18n/es.json`; sidebar labels too.
- Visual components live in `../components/` (the log track viewer demo is `/components/log-viewer/`).
