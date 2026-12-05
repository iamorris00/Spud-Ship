# Corpus · Lab 7.1

One JSON object per clause in `<jurisdiction>/clauses.jsonl`, with `jurisdiction`, `instrument`, `clause_id`, `title`, `text`, `source_url`, `licence` and `language`. Built by `site/scripts/lab7_1_build_corpus.py` from the files that `site/scripts/lab7_1_fetch_sources.py` downloads. This is a teaching copy: always check the official source before using a rule.

| Folder | Instrument | Clauses | Source | Terms |
|---|---|---|---|---|
| `us/` | 30 CFR Part 250 Subpart Q, Decommissioning Activities (BSEE), §§250.1700–250.1754 (reserved sections are empty) | 34 | eCFR, current to 3 Dec 2026: https://www.ecfr.gov/current/title-30/chapter-II/subchapter-B/part-250/subpart-Q | US federal regulation, public domain (17 U.S.C. 105) |
| `no/` | Activities Regulations ch. XV §§81–89 and Facilities Regulations ch. VIII §§48–54 (English translation) | 16 | Havtil: https://www.havtil.no/en/regulations/all-acts/ | **Source: Havtil (Norwegian Ocean Industry Authority).** Havtil's copyright page (dated 19 March 2025): "You may reuse Havtil's material free of charge in any format or media, provided that Havtil is credited." The Norwegian text is the legally binding version. |
| `co/` | Resolución 40164 de 18 de marzo de 2026, Ministerio de Minas y Energía (in force; repeals Res. 40622 de 2023). Articles 1–73; arts. 57–64 are plug integrity tests | 73 | https://normativame.minenergia.gov.co/normatividad/7660/norma/ (PDF, 33 pages, D.O. 53.434 of 20/03/2026) | Official act of the Colombian State (public law) |
| `br/` | ANP Resolução 46/2016 (SGIP) and 817/2020 (descomissionamento) | 0 | see `br/README.md` | **Pending: official text not obtained** |

## Known limits

- **Colombia, extraction noise.** The official PDF is a scan. Its text was machine-extracted (pdfminer) and page headers removed. Some sentences have words out of order or OCR errors (for example "sín" for "sin", "0" for "o"). Quote checks ignore accents and case, but a quote copied from the PDF can still fail where the extraction scrambled the words. Open the official PDF before relying on a Colombian quote.
- **US tables.** The plugging table in §250.1715 is flattened to one line per cell, so a chunk may start in the right-hand column without its "If you have ..." row label.
- **Norway.** Only the regulation text; Havtil's guidance ("Veiledning") is not included.
