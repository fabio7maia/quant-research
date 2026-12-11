# Fase 2, descoberta de fatores: relatório final

2026-12-11. Dados até 2026-12-09. Não é aconselhamento de investimento e não autoriza ordens.

## Resposta

**Não encontrámos evidência credível de que um método quantitativo simples, com estes fatores e estes dados,
consiga superar o S&P 500.** A decisão é **STOP**: não vale a pena continuar a investir tempo nesta linha.

Isto não prova que a vantagem não exista. Prova que não a conseguimos distinguir do acaso.

## Porquê

- Testaram-se **14 fatores** de momentum, crescimento, qualidade, valor, surpresa de resultados e risco em
  cerca de 275 empresas por mês, de 2013 a 2026, com critérios fixados antes de ver qualquer retorno.
- **Nenhum passou.** O melhor, o momentum a 6 meses, tem um IC de 0,036 e perde a significância ao contar que
  se testaram 14.
- **A decisão não depende das dúvidas sobre os dados:** é a mesma nas 12 sensibilidades.
- **O crescimento do CFO**, base das estratégias mais promissoras da fase anterior, não ordena as empresas
  (IC -0,003) e não acrescenta nada ao momentum.

## Resultados por pergunta

| Pergunta | Resposta |
|---|---|
| Os dados são fiáveis? | O suficiente para esta conclusão. 110 de 126 liquidações confirmadas na SEC e 4 corrigidas; MRNA confirmada; falta a cisão da DF ([DATA_INTEGRITY.md](DATA_INTEGRITY.md)) |
| Os fatores distinguem as empresas com melhores retornos? | Não de forma demonstrável ([FACTOR_RESULTS.md](FACTOR_RESULTS.md)) |
| O momentum explica a S02 e a S06? | O CFO não acrescenta informação ao momentum; o próprio momentum é fraco |
| Que carteira bate o SPY? | Não se construíram carteiras ([PORTFOLIO_RESULTS.md](PORTFOLIO_RESULTS.md)) |
| Há hipóteses para validar no futuro? | Nenhuma ([PROSPECTIVE_PROTOCOL.md](PROSPECTIVE_PROTOCOL.md)) |

## Limites desta conclusão

- **Potência baixa.** Só um IC verdadeiro de 0,05 a 0,07 seria detetado.
- Só S&P 500, sem financeiras; empresas pequenas ou outros mercados não foram estudados.
- 2013-2026 já tinha sido observado e não há um período limpo.
- Faltam no universo comum BRK-B, V e, em muitas datas, GOOG/GOOGL.
- Sem estimativas de analistas.
- A evidência externa foi lida sobretudo em resumos.

## Custo de oportunidade e recomendação

- **Parar a pesquisa de fatores sobre o S&P 500 com dados gratuitos.** Mais combinações sobre os mesmos 13 anos
  aumentariam a probabilidade de um falso positivo, não o conhecimento.
- **Não comprar dados.** Nada nesta investigação mostra que uma limitação paga seja a causa do resultado.
- Para o objetivo inicial, não há aqui razão para preferir uma seleção ativa a uma estratégia passiva no S&P
  500.
- Reabrir só com uma razão nova (um mecanismo económico não testado ou um mercado diferente) e um protocolo
  novo, nunca com variantes dos fatores já vistos.

## Definição de concluído

| Critério | Estado |
|---|---|
| Problemas de dados resolvidos ou quantificados | Cumprido |
| Hipóteses prioritárias testadas com dados reais | Cumprido (14 primários, 6 secundários) |
| Fatores avaliados individualmente | Cumprido |
| Combinações comparadas com benchmarks | **Não feito:** o ponto de decisão parou antes. Os blends CFO/momentum foram avaliados só como fatores |
| Risco, custos e significância | Significância avaliada; risco e custos não se aplicam sem carteiras |
| Positivos e negativos documentados | Cumprido ([NEGATIVE_RESULTS.md](NEGATIVE_RESULTS.md)) |
| Reprodutível | Cumprido, ver abaixo |
| Explícito se há base para validação prospetiva | Cumprido: não há |

## Reprodução

Requer os snapshots locais em `data/` (não estão no Git; ver [DATA_SOURCES.md](../../DATA_SOURCES.md)). Os
documentos da SEC descarregam-se com `ingestion.sec_docs`.

```bash
.venv/bin/python -m ingestion.normalize --help     # snapshot sec-universe-v2-fd1, --allowlist fd-v1
.venv/bin/python -m validation.pit_build --version v4 --derived security-master-v3 \
  --master results/independent-audit/coverage/dataset-v3/security_master.csv --facts sec-universe-v2-fd1 \
  --fd-facts --price-overrides datasets/price_overrides.csv --settlement-overrides datasets/settlement_overrides.csv
.venv/bin/python -m validation.pit_build_hist
.venv/bin/python -m factors.panel --pit data/pit/sp500pit-v4 --out data/derived/panel-fd-v1 --feature-set fd-v1
#   repetir com --variant df_void | dxc_frc_void | f17_yahoo, e com sp500hist-v1 --feature-set fdhist-v1
.venv/bin/python -m validation.factor_eval --stage factors
.venv/bin/python -m validation.fd_report --check
.venv/bin/python -m unittest discover -s tests
```

A avaliação só corre se o código e os dados coincidirem com os hashes do protocolo congelado.
