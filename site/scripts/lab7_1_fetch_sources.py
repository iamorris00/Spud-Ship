"""Lab 7.1: download the official regulation texts into SPUDSHIP_DATA_DIR/lab7.1/raw (never into the repo).

Usage: python site/scripts/lab7_1_fetch_sources.py
Then:  python -I site/scripts/lab7_1_build_corpus.py <SPUDSHIP_DATA_DIR>/lab7.1/raw
       (Colombia: first extract the PDF text to raw/co/res40164_pm.txt, e.g. with pdfminer.six:
        pdf2txt.py raw/co/res40164.pdf > raw/co/res40164_pm.txt)

Brazil is listed but NOT fetched: the official text of ANP Res. 46/2016 and 817/2020 is published on
atosoficiais.com.br, which refused scripted downloads when this lab was built. Open those links in a browser.
"""
import gzip
import os
import urllib.request
from pathlib import Path

SOURCES = {
    # US: eCFR versioner API, 30 CFR 250 Subpart Q (public domain). Served gzip-compressed.
    "q.xml": "https://www.ecfr.gov/api/versioner/v1/full/2026-12-03/title-30.xml?part=250&subpart=Q",
    # Norway: Havtil, full English text of each regulation (reuse with credit to Havtil).
    "act.html": "https://www.havtil.no/en/regulations/all-acts/the-activities-regulations3/",
    "t_the-facilities-regulations3.html": "https://www.havtil.no/en/regulations/all-acts/the-facilities-regulations3/",
    # Colombia: Resolución 40164 de 2026, MinEnergía, official PDF (33 pages).
    "co/res40164.pdf": "https://normativame.minenergia.gov.co/loader.php?lServicio=Tools2&lTipo=descargas&lFuncion=descargar&idFile=8071",
}
BRAZIL_UNCONFIRMED = {
    "ANP Resolução 46/2016 (SGIP)": "https://atosoficiais.com.br/anp/resolucao-n-46-2016?origin=instituicao&q=46/2016",
    "ANP Resolução 817/2020 (descomissionamento)": "https://atosoficiais.com.br/anp/resolucao-n-817-2020-dispoe-sobre-o-descomissionamento-de-instalacoes-de-exploracao-e-de-producao-de-petroleo-e-gas-natural-a-inclusao-de-area-terrestre-sob-contrato-em-processo-de-licitacao-a-alienacao-e-a-reversao-de-bens-o-cumprimento-de-obrigacoes-remanescentes-a-devolucao-de-area-e-da-outras-providencias?origin=instituicao&q=817/2020",
}


def main():
    root = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data")) / "lab7.1" / "raw"
    for name, url in SOURCES.items():
        out = root / name
        out.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "spudship-course-fetch", "Accept-Encoding": "gzip"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                data = gzip.decompress(data)
        out.write_bytes(data)
        print(f"{name}: {len(data):,} bytes")
    print("Brazil (unconfirmed, not fetched; open in a browser):")
    for title, url in BRAZIL_UNCONFIRMED.items():
        print(f"  {title}: {url}")


if __name__ == "__main__":
    main()
