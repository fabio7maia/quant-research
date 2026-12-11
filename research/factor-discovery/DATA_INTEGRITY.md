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
- Os documentos da SEC das liquidações (395 ficheiros de 150 filings) foram descarregados pelo utilizador e
  lidos localmente.

## Resultados por tema

| Tema | Resultado | Estado |
|---|---|---|
| MRNA, 2026-08-19 (+177%) | Real: resultados de fase 3 de uma vacina contra o melanoma. Volume visto numa fonte 185 M (nos dados, cerca de 199 M). Não há 8-K nesse dia | Confirmado |
| Outros movimentos | Desde 2013: 293 dias-membro acima de 25% e 30 acima de 40%. Dos 40 verificados externamente (acima de 40%, ou de 2025-26 sem explicação local), 38 confirmados; DXC 2020-03-24 e FRC 2023-05-03 por resolver | Quantificado |
| DF, 2013-05-24 (-50,5%) | **Falta a cisão da WhiteWave** ([10-Q](https://www.sec.gov/Archives/edgar/data/0000931336/000119312513326986/d546030d10q.htm)). A queda não é a perda do acionista. Sem o preço da WWAV não se corrige | Sensibilidade |
| Cisões (F17) | 107 eventos reproduzem o retorno ajustado e os rácios dos 9 casos F17 estão confirmados. Falta verificar o fecho do primeiro dia das filiais | Reduzido, não fechado |
| Liquidações | 126 desde 2013. Com os documentos da SEC: 110 confirmadas, 4 corrigidas, 12 por resolver | Ver abaixo |
| Suspensões e falhas de fonte | 119 sessões-membro sem preço: 106 entre o fim da série e a saída do índice, 13 sem negociação. Os casos verificados explicam-se por aquisições ou suspensões | Resolvido |
| Dividendos | O preço ajustado já inclui as cisões. A coluna `dividends` ainda mostra o valor da cisão em 7 datas e não pode ser somada | Regra de código |
| Setor | O SIC atual serve de recurso em 250 datas-membro no v3. A análise principal passa a tratá-las como `UNKNOWN`; o SIC atual fica como sensibilidade | A aplicar na fd-07/08 |
| Identidades e classes | 7 não verificadas (AMTM, FRC, OKTA, SBNY, SOLS, TWLO, VYLR), 11 sem cobertura, 7 classes duplicadas, 3 sucessões falhadas (BKR, ENDP, WBA), Viatris com contas da Upjohn em 12 datas | Quantificado |
| Fundamentais antes da divulgação | Nenhum facto disponível antes do fim do período. A data de disponibilidade posterior à entrega reflete aceitações depois das 17h30 | Verificado |
| Retornos futuros | Todos os estados explicados, mas há 52 observações (8 empresas) cuja série acaba depois da saída do índice sem liquidação e que usam o último preço | Sensibilidade |
| Testes Python em CI (F16) | Workflow em todos os PRs, 177 testes na altura, 1 saltado por precisar de dados locais | Fechado |

## Liquidações

Comparação do que os documentos dizem que o acionista recebeu com o último preço usado (tolerância de 2%).
Evidência e citações em `datasets/settlement_evidence.csv`.

| Título | Corrigido para (USD por ação) | Diferença face ao último fecho |
|---|---|---|
| ANSS, 2025-07-17 | 394,06 (0,3399 SNPS + 199,91) | +5,3% |
| HES, 2025-07-18 | 155,16 (1,025 CVX) | +4,2% |
| CCE, 2016-05-31 | 53,31 (1 CCEP + 14,50), com o primeiro fecho da CCEP | +3,4% |
| WBA, 2025-08-28 | 11,45, com o direito contingente a 0 | -4,4% |

- **12 por resolver:** falta o preço da adquirente (ALXN, BXLT, EMC, KSU, NFX, SE), há rateio sem valor
  médio publicado (ANDV, BRCM, GGP) ou o documento não dá o valor (SIAL, SIVB, SBNY).
- **Direitos contingentes** valem 0 na base. Nominais: WBA 3 USD, ABMD 35, HOLX 3 e CELG 9 (o da CELG era
  negociado em bolsa, por isso o valor 0 subestima o que o acionista recebeu).
- Algumas confirmações ficam perto do limite de 2% (CB, DD, TWX, CELG, DISCK).

## Sensibilidades obrigatórias

1. DF 2013-05-24: retorno do dia anulado.
2. DXC 2020-03-24 e FRC 2023-05-03: dia anulado.
3. SIVB e SBNY: liquidação a zero.
4. Liquidações não resolvidas e séries que acabam sem liquidação: retorno final de -30% e de 0% sobre o último
   preço. O valor de -30% (Shumway, 1997) ainda não foi confirmado no texto original.
5. Direitos contingentes ao nominal (WBA, ABMD, HOLX, CELG).
6. F17: retorno do Yahoo nos 9 dias de cisão.
7. Setor atual (SIC) onde não há setor histórico.

## O que continua incerto

- Movimentos de 25% a 40% anteriores a 2025, e tudo o que é anterior a 2013, não foram verificados fora dos
  dados.
- O caso DF mostra que pode haver outras distribuições em falta, sobretudo menores, que o varrimento não
  apanha.
- **F20:** o preço de execução é o ajustado, uma aproximação que se mantém.
- **F22:** não existe um período histórico nunca visto. Só os dados futuros o resolvem.
