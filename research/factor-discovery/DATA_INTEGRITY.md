# Integridade dos dados (fase 0)

Data: 2026-12-11. Nenhum fator, ranking ou retorno futuro foi calculado nesta fase. Agregados em
[results/factor-discovery/integrity/](../../results/factor-discovery/integrity/), evidência em
`datasets/*_evidence.csv`, método em `validation/data_integrity.py`.

## Resumo

Não encontrámos um erro de preços que invalide o histórico, mas há incerteza que tem de ser medida:
o que os acionistas receberam em muitas saídas do índice, e pelo menos uma distribuição em falta (DF).
Essas dúvidas entram como sensibilidades obrigatórias na decisão GO/HOLD/STOP.

## Como foi verificado

- Varrimento automático dos dados locais, sem rede.
- Fontes externas para os casos mais relevantes. **A maior parte foi lida em resumos de pesquisa, não na
  página completa.** "Confirmado" num movimento de preço significa o mesmo sinal e magnitude semelhante,
  muitas vezes com uma única fonte secundária. Para alterar um dado exige-se uma fonte primária ou duas
  secundárias independentes.
- Os documentos da SEC das liquidações ainda não foram descarregados (`ingestion.sec_docs`, corrido pelo
  utilizador).

## Resultados por tema

| Tema | Resultado | Estado |
|---|---|---|
| MRNA, 2026-08-19 (+177%) | Real: resultados de fase 3 de uma vacina contra o melanoma. Volume visto numa fonte 185 M (nos dados, cerca de 199 M). Não há 8-K nesse dia | Confirmado |
| Outros movimentos | Desde 2013: 293 dias-membro acima de 25% e 30 acima de 40%. Dos 40 verificados externamente (acima de 40%, ou de 2025-26 sem explicação local), 38 confirmados; DXC 2020-03-24 e FRC 2023-05-03 por resolver | Quantificado |
| DF, 2013-05-24 (-50,5%) | **Falta a cisão da WhiteWave** ([10-Q](https://www.sec.gov/Archives/edgar/data/0000931336/000119312513326986/d546030d10q.htm)). A queda não é a perda do acionista. Sem o preço da WWAV não se corrige | Sensibilidade |
| Cisões (F17) | 107 eventos reproduzem o retorno ajustado e os rácios dos 9 casos F17 estão confirmados. Falta verificar o fecho do primeiro dia das filiais | Reduzido, não fechado |
| Liquidações | 126 desde 2013 (124 ao último fecho, 2 por falha de preço). 115 sem evidência local do que foi pago | Ver abaixo |
| Suspensões e falhas de fonte | 119 sessões-membro sem preço: 106 entre o fim da série e a saída do índice, 13 sem negociação. Os casos verificados explicam-se por aquisições ou suspensões | Resolvido |
| Dividendos | O preço ajustado já inclui as cisões. A coluna `dividends` ainda mostra o valor da cisão em 7 datas e não pode ser somada | Regra de código |
| Setor | O SIC atual serve de recurso em 250 datas-membro no v3. A análise principal passa a tratá-las como `UNKNOWN`; o SIC atual fica como sensibilidade | A aplicar na fd-07/08 |
| Identidades e classes | 7 não verificadas (AMTM, FRC, OKTA, SBNY, SOLS, TWLO, VYLR), 11 sem cobertura, 7 classes duplicadas, 3 sucessões falhadas (BKR, ENDP, WBA), Viatris com contas da Upjohn em 12 datas | Quantificado |
| Fundamentais antes da divulgação | Nenhum facto disponível antes do fim do período. A data de disponibilidade posterior à entrega reflete aceitações depois das 17h30 | Verificado |
| Retornos futuros | Todos os estados explicados, mas 52 séries acabam depois da saída do índice sem liquidação e usam o último preço | Sensibilidade |
| Testes Python em CI (F16) | Workflow em todos os PRs, 177 testes na altura, 1 saltado por precisar de dados locais | Fechado |

## Liquidações

- **WBA (único valor alterado):** receberam 11,45 USD em dinheiro e um direito contingente até 3,00 USD
  ([8-K](https://www.sec.gov/Archives/edgar/data/1618921/000119312525190603/d87240d8k.htm)). Na base o
  direito vale 0.
- **ABMD:** confirmada (380 USD, direito contingente até 35 USD fora da base).
- **SIVB e SBNY:** o fecho fora de bolsa usado não foi visto numa fonte; só se confirma que voltaram a
  negociar abaixo de 1 USD.
- **Restantes:** não verificadas uma a uma, por decisão de âmbito. Só se verificam se a sensibilidade mudar a
  decisão.

## Sensibilidades obrigatórias

1. DF 2013-05-24: retorno do dia anulado.
2. DXC 2020-03-24 e FRC 2023-05-03: dia anulado.
3. SIVB e SBNY: liquidação a zero.
4. Liquidações não verificadas e as 52 séries sem liquidação: retorno final de -30% e de 0% sobre o último
   preço. O valor de -30% (Shumway, 1997) ainda não foi confirmado no texto original.
5. Direitos contingentes ao nominal: WBA a 14,45 USD e ABMD com mais 35 USD.
6. F17: retorno do Yahoo nos 9 dias de cisão.
7. Setor atual (SIC) onde não há setor histórico.

## O que continua incerto

- Movimentos de 25% a 40% anteriores a 2025, e tudo o que é anterior a 2013, não foram verificados fora dos
  dados.
- O caso DF mostra que pode haver outras distribuições em falta, sobretudo menores, que o varrimento não
  apanha.
- **F20:** o preço de execução é o ajustado, uma aproximação que se mantém.
- **F22:** não existe um período histórico nunca visto. Só os dados futuros o resolvem.
