# Brazil · corpus pending

**Unconfirmed: no Brazilian text is in this corpus yet.** The official texts are on ANP's page "Resoluções e Procedimentos" (https://www.gov.br/anp/pt-br/assuntos/exploracao-e-producao-de-oleo-e-gas/seguranca-operacional/resolucoes-procedimentos), which links to:

- ANP Resolução nº 46/2016, Sistema de Gerenciamento da Integridade de Poços (SGIP): https://atosoficiais.com.br/anp/resolucao-n-46-2016
- ANP Resolução nº 817/2020, descomissionamento de instalações: https://atosoficiais.com.br/anp/resolucao-n-817-2020-dispoe-sobre-o-descomissionamento-de-instalacoes-de-exploracao-e-de-producao-de-petroleo-e-gas-natural-a-inclusao-de-area-terrestre-sob-contrato-em-processo-de-licitacao-a-alienacao-e-a-reversao-de-bens-o-cumprimento-de-obrigacoes-remanescentes-a-devolucao-de-area-e-da-outras-providencias

That site refused scripted downloads when this lab was built, so the text was not extracted. Until it is, the two Brazilian questions in `starter/golden_qa.jsonl` are marked `pending` and are not graded. An assistant that answers them anyway is answering from memory.

To add Brazil: save each resolution from a browser, extract one clause per article into `br/clauses.jsonl` with `jurisdiction: "BR"`, `language: "pt"` and the official URL, then give the two golden questions their expected clauses and key quotes.
