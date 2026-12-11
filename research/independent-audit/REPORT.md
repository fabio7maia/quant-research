# Auditoria quantitativa independente: relatório final

Datas dos dados: até 2026-12-09. Protocolo congelado: v3. Gerado por `python -m validation.final_report`
a partir de agregados versionados em `results/independent-audit/`. Não é aconselhamento de investimento,
não valida nenhuma estratégia e não autoriza ordens.

## 1. Resumo executivo

**O que se fez.** Havia 11 regras de seleção de ações (S01 a S11) com resultados muito bons reportados para
2013-2025. Reconstruímos os dados a partir de fontes públicas, tentámos refazer os resultados e depois
testámos as mesmas regras de forma mais exigente: com as empresas que estavam no S&P 500 em cada data
(incluindo as que depois saíram ou desapareceram), usando apenas informação já publicada nessa data.

**O que se encontrou.**

- **Os números originais podem, quase todos, ser refeitos.** 10 das 11 regras dão
  praticamente o mesmo resultado. A S09 não. Refazer um número significa que ele decorre das regras escritas
  e de dados públicos; não significa que a regra funcione.
- **Os números originais assentam em 34 empresas que sobreviveram** até hoje: as que faliram ou foram
  compradas ficaram de fora. Ao passar para o universo completo, a escolha das empresas retira entre
  1,9 e 10,4 pontos de rendimento anual às regras (exceto S09).
- **No teste corrigido, 3 das 11 regras rendem mais do que o S&P 500 (SPY) e
  1 mais do que o Nasdaq-100 (QQQ).** Contra a alternativa mais simples, comprar em partes
  iguais todas as empresas avaliáveis, 6 ficam iguais ou abaixo.
- **Nenhuma regra passa os testes estatísticos** que descontam o facto de se terem experimentado muitas
  combinações. Isto não prova que não exista efeito: com este historial não se consegue distinguir
  habilidade de sorte.
- **Quedas grandes.** Várias regras perderam cerca de metade do valor a certa altura, contra cerca de um
  terço do SPY.

**Conclusão.** Sob as regras congeladas: 6 regras refutadas na versão corrigida,
5 inconclusivas, 0 suportadas. **Nenhuma está validada e nenhuma deve
ser usada com dinheiro.** A única que ainda justifica ser observada com dados futuros é a S02 (no
universo completo +8,2 pontos por ano acima dos pesos iguais), com reservas fortes: o intervalo de
incerteza inclui zero, quase todo o excesso desaparece sem cinco ações (fica +0,9 pontos) e o ano de
2026 depende de uma única ação.

**O que fazer.** Observar apenas: S02. Repensar: S06, S08. Abandonar: S01, S03, S04, S05, S07, S09, S10, S11. Não
integrar nenhuma como sinal.

| ID | Regra | Réplica do original | Teste corrigido | Veredito | Decisão |
|---|---|---|---|---|---|
| S01 | CFOGrowth, 5 nomes, semestral | reproduzida | refutada na versão corrigida | refutada na versão corrigida | abandonar |
| S02 | CFOBlend, 5 nomes, semestral | reproduzida | inconclusiva | reproduzida; inconclusiva na versão corrigida | manter (só observação) |
| S03 | CFOGrowth, 5 nomes, trimestral | reproduzida | refutada na versão corrigida | refutada na versão corrigida | abandonar |
| S04 | E3: quatro carteiras (S01, S06, S07, S10) | reproduzida | inconclusiva | reproduzida; inconclusiva na versão corrigida | abandonar |
| S05 | E2: consenso, 5 nomes, trimestral | reproduzida | refutada na versão corrigida | refutada na versão corrigida | abandonar |
| S06 | CFOBlend, 5 nomes, trimestral | reproduzida | inconclusiva | reproduzida; inconclusiva na versão corrigida | melhorar |
| S07 | Rentabilidade, 5 nomes, trimestral | reproduzida | inconclusiva | reproduzida; inconclusiva na versão corrigida | abandonar |
| S08 | CashQuality, 5 nomes, trimestral | reproduzida | inconclusiva | reproduzida; inconclusiva na versão corrigida | melhorar |
| S09 | QARP4, 10 nomes, trimestral | não reproduzida | refutada na versão corrigida | refutada na versão corrigida | abandonar |
| S10 | EqualFactors, 5 nomes, trimestral | reproduzida | refutada na versão corrigida | refutada na versão corrigida | abandonar |
| S11 | E4: seis calendários da S01 | reproduzida | refutada na versão corrigida | refutada na versão corrigida | abandonar |

## 2. Como ler este relatório

- **CAGR**: rendimento anual composto. **Queda máxima**: maior perda desde um pico. **Sharpe**: rendimento
  por unidade de oscilação. **pp**: pontos percentuais.
- **Original reproduzido** (motor "legacy"): as regras como foram escritas, com as suas aproximações.
- **Corrigido**: as mesmas fórmulas com informação datada pela aceitação na SEC, sem espreitar o dia de
  execução, com setor histórico, custos exatos e saídas de empresas tratadas.
- **Universos**: U34 (as 34 originais), U150 (amostra por hash), U_PIT (S&P 500 em cada data, o principal),
  U_UNSEEN (U_PIT sem os nomes já usados em testes fundamentais; os preços já tinham sido vistos), U_SEEN
  (o complemento).
- **Nenhum período é um holdout.** 2013-2025 e janeiro a novembro de 2026 já tinham sido estudados. Só os
  dias de dezembro de 2026 são novos e não permitem concluir nada.
- Todos os resultados incluem uma comissão de 0,10% sobre o valor transacionado; não incluem
  impostos, câmbio, spreads de mercado nem impacto no preço.
- As siglas F01 a F27 são os problemas encontrados (secção 3 e [AUDIT_FINDINGS.md](AUDIT_FINDINGS.md)).

## 3. Problemas encontrados e o que foi corrigido

P0 invalida ou infla materialmente a conclusão principal; P1 viés material ou bloqueio de uma entrega; P2
correção ou completude de efeito limitado ou desconhecido; P3 higiene. "Corrigido" refere-se ao motor ou ao
código desta auditoria: **o desenho original continua a ter o problema**.

| ID | Sev. | Problema | Estado |
|---|---|---|---|
| F01 | P0 | As 34 empresas são sobreviventes | Corrigido no universo U_PIT; medido |
| F02 | P0 | As regras de destaque são as melhores de muitas tentativas, sem correção | Medido (Reality Check, SPA, Holm, DSR); não corrigível retroativamente |
| F03 | P1 | Usa documentos entregues no próprio dia do sinal | Corrigido no motor corrigido |
| F04 | P1 | A seleção olha para o dia de execução | Corrigido no motor corrigido |
| F05 | P1 | Setor atual (SIC) aplicado a todo o passado | Corrigido no motor corrigido |
| F06 | P1 | Não havia registo mestre de títulos | Corrigido; ficam nomes por identificar |
| F07 | P1 | Nenhuma regra tinha sido corrida com dados reais neste código | Fechado |
| F08 | P1 | Datas fixas no código | Corrigido nos caminhos desta auditoria; restos na bateria antiga e em `backtesting.run` |
| F09 | P1 | S09 não estava implementada | Implementada; não reproduzida |
| F10 | P1 | Normalização escrevia todos os factos SEC para disco | Corrigido |
| F11 | P2 | Cálculo de fatores não escalava | Corrigido |
| F12 | P2 | Elegibilidade da S08 diferente | Resolvido pelo protocolo v2; sem efeito |
| F13 | P2 | Faltavam PO2, PO3 e PO4 | Corrigido; checkpoints reproduzidos |
| F14 | P2 | Bateria de robustez estreita | Corrigido |
| F15 | P2 | Protocolo independente abortava e só testava S01-S05 | Corrigido em `validation/inference_run.py`; `validation/independent.py` não foi reescrito |
| F16 | P2 | Sem CI; os testes Python só correm à mão | **Em aberto** |
| F17 | P2 | Cisões (spin-offs) podem estar mal ajustadas nos preços | **Em aberto**: não se sabe que fonte está certa |
| F18 | P2 | Uma etiqueta de menor prioridade substitui a principal | Quantificado; regra mantida |
| F19 | P2 | Cálculo aproximado da comissão | Corrigido no motor corrigido; efeito desprezável |
| F20 | P2 | Preço ajustado usado como preço de execução | **Não corrigido** (aproximação documentada) |
| F21 | P2 | Saídas sem cotação ignoradas | Corrigido no motor corrigido |
| F22 | P1 | Nenhum período limpo para teste | **Não corrigível**; só dados futuros |
| F23 | P3 | Convenção de duração inconsistente | Mantida; sem efeito |
| F24 | P3 | Catálogo de candidatos errado | Corrigido |
| F25 | P3 | As fontes mudam com o tempo | Mitigado com checksums |
| F26 | info | SPY e QQQ reproduzem o valor reportado | Confirmado |
| F27 | P2 | CFO lido de uma única etiqueta | Corrigido por alternativa no motor corrigido; limitação em 900 de 4202 períodos |

Outros avisos de dados: a subida de uma ação (MRNA) em 2026-08-19 só existe numa fonte de preços; o movimento
de DF em 2013-05-24 é suspeito; uma série (BBBY-202305) tem um buraco tratado como suspensão; a Viatris usa
para 2019-12 a 2020-11 contas de outro negócio. Nada foi removido nem alterado nos dados.

## 4. Dados e cobertura

- **Fontes**: SEC (company facts, submissions, Financial Statement Data Sets, lista de CIK), obtidas pelo
  utilizador com acesso identificado; sp500-data (preços e composição do índice); Yahoo (réplica original);
  biblioteca French (fatores e setores). Ver [DATA_SOURCES.md](../../DATA_SOURCES.md). Os dados em bruto
  ficam só na máquina local e não são redistribuídos.
- **Último dia**: 2026-12-09.
- **Universo**: 781 etiquetas do S&P 500 desde 2013-01-02. Com identidade verificada:
  99,9% dos dias-membro; com preço: 99,99%.
- **Cobertura no teste principal** (identidade, janela de preços e relatório anual anterior):
  99,1% dos pares empresa-data em 2013-2025, acima do mínimo de 75%.
- **Elegibilidade é outra coisa**: só 61,5% dos pares são avaliáveis pelas regras (em média
  309 empresas por data), porque bancos, seguradoras e outras não reportam as rubricas exigidas.
  As conclusões aplicam-se à parte do índice que as regras conseguem avaliar.
- **Nada foi descartado em silêncio**: 11 etiquetas nunca têm cobertura e 212
  nunca são elegíveis; lista nome a nome em
  `results/independent-audit/coverage/dataset-v3/pit_coverage_by_name.csv`.
- **Reexpressões contabilísticas**: contadas em [DATA_COVERAGE.md](DATA_COVERAGE.md); o motor corrigido usa
  o valor conhecido em cada data.

Manifestos das fontes e respetivos checksums:

| Manifesto de fonte (results/independent-audit/sources/) | sha256 |
|---|---|
| core34-v2.json | e6a1a2e0388e731f748d86c76cf399e720d37c7bea70ffa330d0d9f162691934 |
| fsds-v1.json | 99ca8d448773b299288bc6d446a60f43c06e86279b152ac7a80dd20243b8c3bb |
| market34-v2.json | bc834c2ac98534d6691ac58b4acf97e850442ab92f3b68a7909ec09cb1f4fdcc |
| names-v1.json | 381c7dc80466078ca506436d3ba906c811bfed3b1019b6cd3217ff33109b298e |
| sec-index-v1.json | 5dd45290ac846e0c08bac04561d1f2c611374eaa2de7afdfc0e786d47643e92b |
| sec-submissions-v1.json | 9e76305c6f8fe6b750940ff05c1be6e92a366916b574167a26fab38196460f83 |
| sec-submissions-v2.json | 3e3544fa8c173373770aa6e24c483b4867775a70a4e7f5049fe53032722d0ed6 |
| sec-universe-v1.json | ab87cb8c41e481863f7262bdf0103e30c7eb2adadbc9bdfea20c3e28e93c735e |
| sec-universe-v2.json | b401ab1eb4087a7fa78d2e39f5454cdf8e72aa0937597e0174c5f4a548415061 |
| sp500-v1.json | 6eeca73e632cc7efdd3df839e7a3331d814e3094022a1dd455ecca2cc632102b |

## 5. Método

1. **Protocolo congelado** antes dos resultados (v1 e v2), e v3 antes de qualquer resultado no universo
   alargado, decidido só com dados de cobertura. Ver [PROTOCOL.md](PROTOCOL.md),
   [PROTOCOL-v2.md](PROTOCOL-v2.md), [PROTOCOL-v3.md](PROTOCOL-v3.md).
2. **Réplica** com o motor original (já existente no repositório, escrito para seguir o método original; não
   é uma segunda implementação feita de raiz).
3. **Decomposição** da diferença, uma alteração de cada vez.
4. **Avaliação corrigida** em cinco universos e todas as janelas.
5. **Robustez**: custos, número de posições, frequência e calendário, regimes, exclusão dos maiores
   contribuidores, 1000 carteiras aleatórias, bootstrap por blocos.
6. **Inferência**: 144 configurações, testes múltiplos, regressões de fatores, walk-forward.

Tolerâncias de reprodução: CAGR 0,05 pp, queda máxima 0,10 pp, Sharpe 0,01, capital
final 0,5%. "Reproduzida parcialmente": CAGR a menos de 1 pp, queda a menos de 3 pp e o mesmo sinal
contra SPY e QQQ.

## 6. Original contra reproduzido (2013-2025)

Cada célula é "reportado / reproduzido". 517 linhas de controlo da réplica de S01-S08, S10, S11
e controlos ficam dentro da tolerância. A S09 falha por pouco o limite da reprodução parcial (diferença de
CAGR de -1,014 pp) e nada foi ajustado para o passar.

| Estratégia | CAGR % | Queda máxima % | Sharpe | Capital final USD | Estado |
|---|---|---|---|---|---|
| S01 | 20,49 / 20,49 | -31,73 / -31,73 | 1,05 / 1,05 | 112 634 / 112 634 | reproduzida |
| S02 | 20,30 / 20,30 | -30,21 / -30,21 | 1,04 / 1,04 | 110 370 / 110 370 | reproduzida |
| S03 | 19,05 / 19,05 | -27,51 / -27,51 | 0,97 / 0,97 | 96 427 / 96 427 | reproduzida |
| S04 | 18,38 / 18,38 | -29,97 / -29,97 | 1,02 / 1,02 | 89 539 / 89 539 | reproduzida |
| S05 | 16,58 / 16,58 | -27,15 / -27,15 | 0,89 / 0,89 | 73 382 / 73 382 | reproduzida |
| S06 | 18,64 / 18,64 | -28,86 / -28,86 | 0,97 / 0,97 | 92 210 / 92 210 | reproduzida |
| S07 | 16,57 / 16,57 | -32,59 / -32,59 | 0,93 / 0,93 | 73 358 / 73 358 | reproduzida |
| S08 | 17,25 / 17,25 | -43,79 / -43,79 | 0,81 / 0,81 | 79 103 / 79 103 | reproduzida |
| S09 | 16,21 / 15,20 | -35,11 / -35,11 | 0,90 / 0,85 | 70 434 / 62 848 | não reproduzida |
| S10 | 17,35 / 17,35 | -35,15 / -35,15 | 0,90 / 0,90 | 79 954 / 79 954 | reproduzida |
| S11 | 17,31 / 17,31 | -30,96 / -30,96 | 0,94 / 0,94 | 79 569 / 79 569 | reproduzida |
| EqualWeight | 14,50 / 14,50 | -35,88 / -35,88 | 0,88 / 0,88 | 58 108 / 58 108 | reproduzida |
| SPY | 14,55 / 14,55 | -33,72 / -33,72 | 0,89 / 0,89 | 58 421 / 58 421 | reproduzida |
| QQQ | 19,56 / 19,56 | -35,12 / -35,12 | 0,96 / 0,96 | 101 880 / 101 880 | reproduzida |

## 7. Porque o resultado corrigido é diferente

Pontos de CAGR em 2013-2025, passos acumulados. A S09 é comparada em U150 e as restantes em U_PIT.
**A repartição depende da ordem dos passos**, porque carteiras de cinco nomes não são aditivas; os intervalos
estão em [ATTRIBUTION.md](ATTRIBUTION.md).

| Estratégia | CAGR original % | CAGR corrigido % | Diferença pp | Escolha das empresas | Setor e CFO | Dados e identidade | Momento da informação | Resto |
|---|---|---|---|---|---|---|---|---|
| S01 | 20,49 | 11,07 | -9,42 | -10,40 | +1,06 | +0,22 | -0,41 | +0,12 |
| S02 | 20,30 | 20,91 | +0,61 | -4,26 | +2,55 | +1,92 | +0,28 | +0,12 |
| S03 | 19,05 | 8,92 | -10,14 | -8,74 | -1,69 | +0,04 | +0,14 | +0,12 |
| S04 | 18,38 | 13,06 | -5,32 | -5,41 | +0,19 | +0,19 | -0,14 | -0,16 |
| S05 | 16,58 | 8,62 | -7,96 | -4,93 | -3,46 | +0,60 | -0,25 | +0,08 |
| S06 | 18,64 | 17,87 | -0,77 | -1,92 | +0,20 | +0,35 | +0,52 | +0,09 |
| S07 | 16,57 | 14,24 | -2,33 | -5,35 | +2,14 | +0,83 | +0,07 | -0,02 |
| S08 | 17,25 | 17,95 | +0,69 | -2,43 | -2,79 | +5,15 | +0,60 | +0,17 |
| S09 | 15,20 | 15,57 | +0,38 | -0,30 | +0,63 | +0,11 | 0,00 | -0,06 |
| S10 | 17,35 | 4,07 | -13,28 | -5,40 | -5,08 | -0,99 | -0,82 | -0,99 |
| S11 | 17,31 | 7,79 | -9,51 | -8,56 | -1,19 | +0,27 | -0,15 | +0,12 |

## 8. Resultados atualizados (motor corrigido)

### 8.1 U_PIT, 2013-2025 (já estudado)

| Estratégia | CAGR % | Total % | Queda máx. % | Sharpe | Sortino | Calmar | Rotação/ano | Custos USD | Capital final USD | Nomes | Peso máx. médio % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 11,07 | 291 | -51,9 | 0,53 | 0,76 | 0,21 | 1,37 | 854 | 39 115 | 5 | 23,5 |
| S02 | 20,91 | 1079 | -44,2 | 0,81 | 1,15 | 0,47 | 1,58 | 1 331 | 117 879 | 5 | 23,5 |
| S03 | 8,92 | 203 | -56,2 | 0,45 | 0,64 | 0,16 | 1,98 | 1 239 | 30 340 | 5 | 22,5 |
| S04 | 13,06 | 393 | -40,6 | 0,63 | 0,89 | 0,32 | 1,46 | 905 | 49 265 | 15 | 14,9 |
| S05 | 8,62 | 193 | -53,3 | 0,44 | 0,61 | 0,16 | 2,10 | 1 049 | 29 272 | 5 | 22,1 |
| S06 | 17,87 | 747 | -48,3 | 0,70 | 0,99 | 0,37 | 2,19 | 1 658 | 84 725 | 5 | 22,5 |
| S07 | 14,24 | 464 | -34,8 | 0,73 | 1,05 | 0,41 | 0,79 | 533 | 56 430 | 5 | 21,8 |
| S08 | 17,95 | 754 | -51,6 | 0,71 | 1,05 | 0,35 | 1,14 | 1 106 | 85 414 | 5 | 22,7 |
| S09 | 11,65 | 319 | -31,8 | 0,62 | 0,89 | 0,37 | 1,47 | 904 | 41 886 | 10 | 11,4 |
| S10 | 4,07 | 68 | -50,5 | 0,28 | 0,39 | 0,08 | 1,44 | 573 | 16 791 | 5 | 22,1 |
| S11 | 7,79 | 165 | -50,2 | 0,43 | 0,60 | 0,16 | 1,41 | 698 | 26 515 | 9 | 21,1 |
| EW-Q | 12,94 | 386 | -36,9 | 0,79 | 1,12 | 0,35 | 0,29 | 178 | 48 633 | 305 | 0,5 |
| EW-S | 12,72 | 374 | -36,9 | 0,79 | 1,11 | 0,34 | 0,22 | 130 | 47 368 | 303 | 0,5 |
| EW-E4 | 12,73 | 375 | -37,0 | 0,79 | 1,11 | 0,34 | 0,23 | 136 | 47 472 | 310 | 0,5 |
| S09-EW | 12,62 | 369 | -37,1 | 0,79 | 1,11 | 0,34 | 0,28 | 167 | 46 853 | 277 | 0,5 |
| SPY | 14,56 | 485 | -33,7 | 0,89 | 1,25 | 0,43 | 0,04 | 10 | 58 469 | 1 | 100,0 |
| QQQ | 19,56 | 919 | -35,1 | 0,96 | 1,37 | 0,56 | 0,04 | 10 | 101 889 | 1 | 100,0 |

### 8.2 U_PIT, contínuo 2013 a 2026-12-09

| Estratégia | CAGR % | Total % | Queda máx. % | Sharpe | Sortino | Calmar | Rotação/ano | Custos USD | Capital final USD | Nomes | Peso máx. médio % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 7,98 | 191 | -51,9 | 0,42 | 0,60 | 0,15 | 1,37 | 947 | 29 140 | 5 | 23,5 |
| S02 | 23,44 | 1780 | -44,2 | 0,81 | 1,20 | 0,53 | 1,61 | 1 830 | 188 038 | 5 | 24,4 |
| S03 | 6,16 | 130 | -56,2 | 0,35 | 0,49 | 0,11 | 2,01 | 1 391 | 22 993 | 5 | 22,5 |
| S04 | 11,13 | 335 | -47,2 | 0,53 | 0,75 | 0,24 | 1,47 | 1 077 | 43 521 | 15 | 14,9 |
| S05 | 8,26 | 202 | -56,6 | 0,41 | 0,58 | 0,15 | 2,06 | 1 160 | 30 218 | 5 | 22,3 |
| S06 | 16,81 | 771 | -58,2 | 0,62 | 0,88 | 0,29 | 2,19 | 2 118 | 87 131 | 5 | 22,6 |
| S07 | 11,27 | 342 | -34,8 | 0,60 | 0,85 | 0,32 | 0,80 | 620 | 44 250 | 5 | 21,9 |
| S08 | 16,76 | 767 | -51,6 | 0,67 | 1,00 | 0,33 | 1,17 | 1 338 | 86 666 | 5 | 22,9 |
| S09 | 11,65 | 364 | -31,8 | 0,62 | 0,90 | 0,37 | 1,51 | 1 074 | 46 410 | 10 | 11,4 |
| S10 | 2,21 | 36 | -56,4 | 0,23 | 0,31 | 0,04 | 1,44 | 624 | 13 561 | 5 | 22,2 |
| S11 | 5,01 | 98 | -50,2 | 0,32 | 0,45 | 0,10 | 1,41 | 764 | 19 761 | 9 | 21,1 |
| EW-Q | 13,14 | 458 | -36,9 | 0,81 | 1,15 | 0,36 | 0,29 | 214 | 55 828 | 307 | 0,5 |
| EW-S | 13,01 | 450 | -36,9 | 0,82 | 1,15 | 0,35 | 0,22 | 154 | 54 988 | 305 | 0,5 |
| EW-E4 | 12,97 | 447 | -37,0 | 0,81 | 1,14 | 0,35 | 0,23 | 162 | 54 669 | 312 | 0,5 |
| S09-EW | 12,99 | 448 | -37,1 | 0,82 | 1,16 | 0,35 | 0,28 | 199 | 54 817 | 277 | 0,5 |
| SPY | 14,07 | 526 | -33,7 | 0,87 | 1,22 | 0,42 | 0,04 | 10 | 62 628 | 1 | 100,0 |
| QQQ | 18,69 | 988 | -35,1 | 0,92 | 1,31 | 0,53 | 0,04 | 10 | 108 785 | 1 | 100,0 |

### 8.3 Ano de 2026

Rendimento total do período, sem anualizar. Menos de um ano não é evidência. "Jan-nov" é a janela comparável
com o reportado; "reiniciado" recomeça o capital em janeiro; "contínuo" mantém as carteiras de 2025. Sem a
ação MRNA, o 2026 reiniciado da S02 passa de um ganho de +61,7% para um CAGR de
-12,6%.

| Estratégia | Original reproduzido, jan-nov % | U_PIT jan-nov % | U_PIT 2026 reiniciado % | U_PIT 2026 contínuo % |
|---|---|---|---|---|
| S01 | -6,0 | -26,1 | -26,5 | -25,5 |
| S02 | -3,8 | 57,7 | 61,7 | 59,5 |
| S03 | -2,2 | -26,5 | -25,8 | -24,2 |
| S04 | 0,4 | -12,4 | -10,8 | -11,7 |
| S05 | 9,8 | 5,6 | 3,9 | 3,2 |
| S06 | 0,4 | 1,2 | 2,6 | 2,8 |
| S07 | 7,1 | -21,9 | -22,6 | -21,6 |
| S08 | 3,2 | -1,7 | 1,4 | 1,5 |
| S09 | 10,4 | 10,9 | 8,8 | 10,8 |
| S10 | 0,3 | -2,7 | 3,3 | -19,2 |
| S11 | -4,9 | -28,8 | -28,6 | -25,5 |
| EW-Q | 0,0 | 13,3 | 13,9 | 14,8 |
| SPY | 8,0 | 8,0 | 6,8 | 7,1 |
| QQQ | 7,6 | 7,6 | 6,9 | 6,8 |

### 8.4 Por universo: CAGR % / queda máxima %, 2013-2025

| Estratégia | U34 | U150 | U_PIT | U_UNSEEN | U_SEEN |
|---|---|---|---|---|---|
| S01 | 19,0 / -32 | 20,0 / -44 | 11,1 / -52 | 9,3 / -51 | 17,0 / -43 |
| S02 | 20,5 / -30 | 13,2 / -37 | 20,9 / -44 | 18,0 / -41 | 17,7 / -44 |
| S03 | 17,3 / -28 | 16,5 / -44 | 8,9 / -56 | 10,8 / -44 | 16,3 / -38 |
| S04 | 16,5 / -29 | 14,6 / -37 | 13,1 / -41 | 8,8 / -43 | 16,7 / -36 |
| S05 | 16,2 / -31 | 15,3 / -38 | 8,6 / -53 | 8,7 / -53 | 15,6 / -42 |
| S06 | 17,5 / -30 | 10,9 / -40 | 17,9 / -48 | 11,7 / -55 | 19,0 / -43 |
| S07 | 14,0 / -33 | 12,0 / -33 | 14,2 / -35 | 8,4 / -42 | 15,8 / -30 |
| S08 | 19,2 / -45 | 20,5 / -57 | 17,9 / -52 | 11,2 / -47 | 23,9 / -36 |
| S09 | 15,2 / -38 | 15,6 / -32 | 11,7 / -32 | 11,1 / -41 | 18,6 / -33 |
| S10 | 14,5 / -34 | 12,6 / -32 | 4,1 / -51 | 4,3 / -54 | 14,7 / -44 |
| S11 | 16,5 / -31 | 18,4 / -34 | 7,8 / -50 | 6,7 / -41 | 19,0 / -37 |
| EW-Q | 14,5 / -36 | 12,7 / -39 | 12,9 / -37 | 11,8 / -37 | 15,1 / -36 |
| SPY | 14,6 / -34 | 14,6 / -34 | 14,6 / -34 | 14,6 / -34 | 14,6 / -34 |
| QQQ | 19,6 / -35 | 19,6 / -35 | 19,6 / -35 | 19,6 / -35 | 19,6 / -35 |

### 8.5 Por universo: CAGR % / queda máxima %, contínuo

| Estratégia | U34 | U150 | U_PIT | U_UNSEEN | U_SEEN |
|---|---|---|---|---|---|
| S01 | 17,3 / -32 | 16,8 / -44 | 8,0 / -52 | 5,7 / -52 | 17,8 / -43 |
| S02 | 18,9 / -30 | 11,0 / -37 | 23,4 / -44 | 16,7 / -41 | 18,5 / -44 |
| S03 | 16,7 / -28 | 15,4 / -44 | 6,2 / -56 | 5,8 / -57 | 18,5 / -38 |
| S04 | 15,6 / -29 | 13,8 / -37 | 11,1 / -47 | 5,3 / -49 | 17,5 / -36 |
| S05 | 15,7 / -31 | 14,7 / -38 | 8,3 / -57 | 8,0 / -53 | 16,3 / -42 |
| S06 | 17,0 / -30 | 12,4 / -40 | 16,8 / -58 | 7,5 / -62 | 20,5 / -43 |
| S07 | 13,9 / -33 | 11,1 / -33 | 11,3 / -35 | 3,8 / -58 | 15,9 / -30 |
| S08 | 18,0 / -45 | 19,4 / -57 | 16,8 / -52 | 8,1 / -47 | 26,9 / -36 |
| S09 | 15,6 / -38 | 15,6 / -32 | 11,6 / -32 | 11,4 / -41 | 17,6 / -33 |
| S10 | 13,7 / -34 | 13,6 / -32 | 2,2 / -56 | 3,4 / -54 | 14,8 / -44 |
| S11 | 15,6 / -31 | 17,5 / -34 | 5,0 / -50 | 3,7 / -45 | 20,0 / -37 |
| EW-Q | 13,8 / -36 | 12,8 / -39 | 13,1 / -37 | 11,9 / -37 | 15,5 / -36 |
| SPY | 14,1 / -34 | 14,1 / -34 | 14,1 / -34 | 14,1 / -34 | 14,1 / -34 |
| QQQ | 18,7 / -35 | 18,7 / -35 | 18,7 / -35 | 18,7 / -35 | 18,7 / -35 |

### 8.6 Subperíodos em U_PIT (CAGR %)

| Estratégia | 2013-2016 | 2017-2020 | 2021-2025 |
|---|---|---|---|
| S01 | 15,9 | 12,4 | 6,3 |
| S02 | 14,1 | 21,4 | 26,2 |
| S03 | 22,8 | 6,9 | 0,5 |
| S04 | 12,5 | 16,4 | 9,9 |
| S05 | 7,5 | 14,0 | 5,2 |
| S06 | 15,5 | 19,4 | 18,7 |
| S07 | 10,4 | 22,9 | 10,8 |
| S08 | 26,7 | 15,9 | 12,7 |
| S09 | 17,3 | 9,9 | 9,0 |
| S10 | 7,5 | 9,3 | 0,6 |
| S11 | 11,5 | 12,6 | 2,7 |
| EW-Q | 14,4 | 15,4 | 10,0 |
| SPY | 13,5 | 15,7 | 14,7 |
| QQQ | 16,6 | 28,3 | 15,4 |

### 8.7 Exposição setorial média em U_PIT (% do valor, grupos Fama-French 5)

| Estratégia | Consumo | Tecnologia | Saúde | Indústria | Outros |
|---|---|---|---|---|---|
| S01 | 14 | 33 | 21 | 12 | 19 |
| S02 | 17 | 37 | 14 | 18 | 14 |
| S03 | 14 | 31 | 21 | 13 | 20 |
| S04 | 17 | 38 | 16 | 12 | 16 |
| S05 | 12 | 40 | 17 | 12 | 18 |
| S06 | 15 | 44 | 11 | 17 | 13 |
| S07 | 28 | 28 | 16 | 7 | 20 |
| S08 | 13 | 30 | 8 | 34 | 14 |
| S09 | 27 | 25 | 7 | 27 | 13 |
| S10 | 8 | 49 | 16 | 12 | 15 |
| S11 | 14 | 31 | 21 | 13 | 20 |
| EW-Q | 19 | 25 | 9 | 25 | 21 |

Com 5 nomes, cada posição pesa cerca de um quinto da carteira. Com 20 posições, as 11 regras ficam entre
12,4% e 15,7% de CAGR; com a regra original, as de cinco nomes ficam entre 4,1% e
20,9%. Escolher agora outro número de posições seria ajustar aos resultados.

### 8.8 Último fecho: composições hipotéticas

**Só para investigação. Não é recomendação nem ordem.** Rankings completos em
`results/independent-audit/corrected/latest-2026-12-09.json`.

| Estratégia | Composição hipotética no fecho de 2026-12-09 (U_PIT) |
|---|---|
| S01 | FIX 20%, GEV 20%, MPC 20%, MU 20%, SNDK 20% |
| S02 | BE 20%, HAS 20%, MPC 20%, MU 20%, SNDK 20% |
| S03 | FIX 20%, GEV 20%, MPC 20%, MU 20%, SNDK 20% |
| S04 | MU 20%, SNDK 20%, MPC 10%, STX 10%, ANET 5%, BE 5%, FICO 5%, FIX 5%, FTNT 5%, GEV 5%, IDXX 5%, NVDA 5% |
| S05 | FTNT 20%, MU 20%, NVDA 20%, SNDK 20%, STX 20% |
| S06 | BE 20%, MPC 20%, MU 20%, SNDK 20%, STX 20% |
| S07 | FICO 20%, IDXX 20%, MU 20%, NVDA 20%, SNDK 20% |
| S08 | ECHO 20%, HAS 20%, LITE 20%, META 20%, P 20% |
| S09 | SNDK 10%, MU 10%, WDC 10%, FICO 10%, ADBE 10%, TPR 10%, NVDA 10%, QCOM 10%, PYPL 10%, SOLV 10% |
| S10 | ANET 20%, FTNT 20%, MU 20%, SNDK 20%, STX 20% |
| S11 | FIX 20%, GEV 20%, MPC 20%, MU 20%, SNDK 20% |

## 9. Comparação com SPY, QQQ e pesos iguais

U_PIT, 2013-2025, diferença de CAGR em pp e intervalo de 95% (bootstrap emparelhado, blocos de 63 sessões,
sem correção para testes múltiplos). "Pesos iguais" é o controlo com o mesmo calendário.

| Estratégia | contra SPY | contra QQQ | contra pesos iguais |
|---|---|---|---|
| S01 | -3,5 [-12,4; 6,7] | -8,5 [-17,6; 1,7] | -1,6 [-11,2; 9,0] |
| S02 | +6,4 [-4,3; 18,0] | +1,3 [-9,1; 12,6] | +8,2 [-3,4; 20,4] |
| S03 | -5,6 [-14,9; 4,7] | -10,6 [-20,3; -0,3] | -4,0 [-13,5; 6,3] |
| S04 | -1,5 [-8,5; 5,8] | -6,5 [-13,9; 0,7] | +0,1 [-7,0; 7,7] |
| S05 | -5,9 [-14,6; 3,3] | -10,9 [-19,8; -2,0] | -4,3 [-13,7; 5,7] |
| S06 | +3,3 [-8,4; 16,0] | -1,7 [-13,1; 10,4] | +4,9 [-7,3; 17,4] |
| S07 | -0,3 [-6,9; 6,2] | -5,3 [-13,7; 2,9] | +1,3 [-4,7; 7,9] |
| S08 | +3,4 [-9,1; 18,4] | -1,6 [-15,7; 14,1] | +5,0 [-7,3; 19,3] |
| S09 | -2,9 [-9,8; 4,4] | -7,9 [-16,8; 1,1] | -1,0 [-7,6; 5,6] |
| S10 | -10,5 [-20,0; -0,4] | -15,5 [-24,9; -5,6] | -8,9 [-18,7; 1,8] |
| S11 | -6,8 [-14,6; 1,8] | -11,8 [-19,6; -3,8] | -4,9 [-13,4; 4,2] |

Em U_PIT, 5 regras têm CAGR acima dos pesos iguais, 3 acima do SPY e
1 acima do QQQ. Quando o intervalo inclui zero, o historial não permite afirmar diferença,
nem num sentido nem no outro.

## 10. Evidência estatística e os seus limites

| Estratégia | p bruto | p Holm | Percentil aleatório | DSR (excesso) | Alfa FF5+Mom %/ano (t) |
|---|---|---|---|---|---|
| S01 | 0,62 | 1,00 | 0,43 | 0,04 | -4,4 (-1,0) |
| S02 | 0,08 | 0,88 | 0,99 | 0,45 | +1,3 (0,3) |
| S03 | 0,77 | 1,00 | 0,26 | 0,01 | -5,9 (-1,2) |
| S04 | 0,49 | 1,00 | 0,73 | 0,07 | -3,9 (-1,3) |
| S05 | 0,79 | 1,00 | 0,20 | 0,01 | -7,2 (-2,3) |
| S06 | 0,23 | 1,00 | 0,97 | 0,23 | -1,0 (-0,2) |
| S07 | 0,34 | 1,00 | 0,78 | 0,09 | +0,1 (0,0) |
| S08 | 0,22 | 1,00 | 0,97 | 0,25 | +8,6 (1,5) |
| S09 | 0,61 | 1,00 | 0,50 | 0,03 | -1,6 (-0,5) |
| S10 | 0,92 | 1,00 | 0,02 | 0,00 | -12,9 (-3,7) |
| S11 | 0,85 | 1,00 | 0,00 | 0,01 | -7,1 (-1,8) |

- **Testes múltiplos**: o menor p bruto das 11 hipóteses principais é 0,08; o menor p de Holm é
  0,88.
- **Busca de 144 configurações**: Reality Check e SPA nunca ficam abaixo de 0,31 (contra SPY e
  pesos iguais, nas 34 originais e em U_PIT). A busca real foi maior do que estas 144.
- **Escolher a melhor do passado**: escolhendo cada janeiro a melhor dos três anos anteriores obtém-se, em
  2016-2025, 9,7% ao ano nas 34 (a melhor escolhida a posteriori: 21,2%; pesos
  iguais: 14,7%) e 16,2% em U_PIT (a posteriori: 21,3%; pesos iguais:
  12,6%).
- **Poder de ordenação**: a correlação trimestral média entre pontuação e retorno seguinte em U_PIT está
  entre -0,004 e 0,014 (maior |t|: 0,84).
- **Limites**: 13 coortes anuais e 156 meses dão pouca potência estatística; "não significativo"
  não é "sem efeito". Os bootstraps supõem estacionaridade. Os resultados corrigidos já tinham sido vistos
  quando os testes de inferência foram escritos.
- **"Refutada"** é o rótulo da regra congelada: excesso não positivo e percentil aleatório abaixo de 75, ou
  limite superior do intervalo abaixo de metade do excesso reportado. Nas refutadas aplica-se o primeiro
  ramo, e **os seus intervalos ainda incluem valores positivos** contra os pesos iguais.

## 11. Veredito independente por estratégia

Valores em U_PIT, 2013-2025, salvo indicação. As listas "a favor" e "contra" são geradas dos agregados pelos
mesmos critérios para todas; a "leitura" é o juízo do auditor.

### S01: CFOGrowth, 5 nomes, semestral

**Veredito: refutada na versão corrigida. Decisão: abandonar.**

A favor:

- Réplica do original: reproduzida (CAGR 20,49% contra 20,49% reportado).

Contra:

- U_PIT 2013-2025: -1,6 pp/ano contra os pesos iguais (EW-S); intervalo de 95% -1,6 [-11,2; 9,0] (inclui zero).
- Com custo de 0,25%: -2,0 pp (limiar de relevância económica: 2 pp).
- Nomes nunca usados em testes fundamentais (U_UNSEEN): -2,2 pp.
- Percentil 0,43 contra 1000 carteiras aleatórias comparáveis (a regra de suporte exige 0,95).
- Subperíodos acima dos pesos iguais: 1 de 3.
- Sem os cinco maiores contribuidores o excesso deixa de ser positivo.
- CAGR 11,07% contra SPY 14,56%.
- CAGR 11,07% contra QQQ 19,56%.
- Sharpe 0,53 contra 0,79 dos pesos iguais.
- Queda máxima -51,9% contra -33,7% do SPY.
- Alfa FF5+momentum -4,4%/ano, t -1,0 (não significativo).

Leitura: O valor de destaque do original é reproduzível, mas desaparece quando o universo deixa de ser o dos sobreviventes. Não se conclui que o sinal não tem efeito: o intervalo é largo.

### S02: CFOBlend, 5 nomes, semestral

**Veredito: reproduzida; inconclusiva na versão corrigida. Decisão: manter (só observação).**

A favor:

- Réplica do original: reproduzida (CAGR 20,30% contra 20,30% reportado).
- U_PIT 2013-2025: +8,2 pp/ano contra os pesos iguais (EW-S); intervalo de 95% +8,2 [-3,4; 20,4] (inclui zero).
- Com custo de 0,25%: +7,7 pp (limiar de relevância económica: 2 pp).
- Nomes nunca usados em testes fundamentais (U_UNSEEN): +6,5 pp.
- Percentil 0,99 contra 1000 carteiras aleatórias comparáveis (a regra de suporte exige 0,95).
- Subperíodos acima dos pesos iguais: 2 de 3.
- Sem os cinco maiores contribuidores o excesso continua positivo.
- CAGR 20,91% contra SPY 14,56%.
- CAGR 20,91% contra QQQ 19,56%.
- Sharpe 0,81 contra 0,79 dos pesos iguais.

Contra:

- Queda máxima -44,2% contra -33,7% do SPY.
- Alfa FF5+momentum +1,3%/ano, t 0,3 (não significativo).

Leitura: É a única que fica à frente nos nomes não usados e que se distingue das carteiras aleatórias. Não passa o teste para múltiplas tentativas, o excesso quase desaparece sem os cinco maiores contribuidores, depende do calendário janeiro/julho e o ano de 2026 depende de uma única ação (MRNA). Só vale a pena como hipótese a observar com dados futuros, não como estratégia.

### S03: CFOGrowth, 5 nomes, trimestral

**Veredito: refutada na versão corrigida. Decisão: abandonar.**

A favor:

- Réplica do original: reproduzida (CAGR 19,05% contra 19,05% reportado).

Contra:

- U_PIT 2013-2025: -4,0 pp/ano contra os pesos iguais (EW-Q); intervalo de 95% -4,0 [-13,5; 6,3] (inclui zero).
- Com custo de 0,25%: -4,6 pp (limiar de relevância económica: 2 pp).
- Nomes nunca usados em testes fundamentais (U_UNSEEN): -1,0 pp.
- Percentil 0,26 contra 1000 carteiras aleatórias comparáveis (a regra de suporte exige 0,95).
- Subperíodos acima dos pesos iguais: 1 de 3.
- Sem os cinco maiores contribuidores o excesso deixa de ser positivo.
- CAGR 8,92% contra SPY 14,56%.
- CAGR 8,92% contra QQQ 19,56%.
- Sharpe 0,45 contra 0,79 dos pesos iguais.
- Queda máxima -56,2% contra -33,7% do SPY.
- Alfa FF5+momentum -5,9%/ano, t -1,2 (não significativo).

Leitura: A mesma regra da S01 com calendário trimestral; no universo completo fica abaixo dos pesos iguais.

### S04: E3: quatro carteiras (S01, S06, S07, S10)

**Veredito: reproduzida; inconclusiva na versão corrigida. Decisão: abandonar.**

A favor:

- Réplica do original: reproduzida (CAGR 18,38% contra 18,38% reportado).
- U_PIT 2013-2025: +0,1 pp/ano contra os pesos iguais (EW-Q); intervalo de 95% +0,1 [-7,0; 7,7] (inclui zero).

Contra:

- Com custo de 0,25%: -0,3 pp (limiar de relevância económica: 2 pp).
- Nomes nunca usados em testes fundamentais (U_UNSEEN): -3,0 pp.
- Percentil 0,73 contra 1000 carteiras aleatórias comparáveis (a regra de suporte exige 0,95).
- Subperíodos acima dos pesos iguais: 1 de 3.
- Sem os cinco maiores contribuidores o excesso deixa de ser positivo.
- CAGR 13,06% contra SPY 14,56%.
- CAGR 13,06% contra QQQ 19,56%.
- Sharpe 0,63 contra 0,79 dos pesos iguais.
- Queda máxima -40,6% contra -33,7% do SPY.
- Alfa FF5+momentum -3,9%/ano, t -1,3 (não significativo).

Leitura: A mistura reduz a dispersão mas não acrescenta excesso: no universo completo é praticamente igual aos pesos iguais, com muito mais risco.

### S05: E2: consenso, 5 nomes, trimestral

**Veredito: refutada na versão corrigida. Decisão: abandonar.**

A favor:

- Réplica do original: reproduzida (CAGR 16,58% contra 16,58% reportado).

Contra:

- U_PIT 2013-2025: -4,3 pp/ano contra os pesos iguais (EW-Q); intervalo de 95% -4,3 [-13,7; 5,7] (inclui zero).
- Com custo de 0,25%: -4,9 pp (limiar de relevância económica: 2 pp).
- Nomes nunca usados em testes fundamentais (U_UNSEEN): -3,0 pp.
- Percentil 0,20 contra 1000 carteiras aleatórias comparáveis (a regra de suporte exige 0,95).
- Subperíodos acima dos pesos iguais: 0 de 3.
- Sem os cinco maiores contribuidores o excesso deixa de ser positivo.
- CAGR 8,62% contra SPY 14,56%.
- CAGR 8,62% contra QQQ 19,56%.
- Sharpe 0,44 contra 0,79 dos pesos iguais.
- Queda máxima -53,3% contra -33,7% do SPY.
- Alfa FF5+momentum -7,2%/ano, t -2,3.

Leitura: O consenso de rankings não melhora o resultado; no universo completo fica abaixo.

### S06: CFOBlend, 5 nomes, trimestral

**Veredito: reproduzida; inconclusiva na versão corrigida. Decisão: melhorar.**

A favor:

- Réplica do original: reproduzida (CAGR 18,64% contra 18,64% reportado).
- U_PIT 2013-2025: +4,9 pp/ano contra os pesos iguais (EW-Q); intervalo de 95% +4,9 [-7,3; 17,4] (inclui zero).
- Com custo de 0,25%: +4,3 pp (limiar de relevância económica: 2 pp).
- Percentil 0,97 contra 1000 carteiras aleatórias comparáveis (a regra de suporte exige 0,95).
- Subperíodos acima dos pesos iguais: 3 de 3.
- CAGR 17,87% contra SPY 14,56%.

Contra:

- Nomes nunca usados em testes fundamentais (U_UNSEEN): -0,1 pp.
- Sem os cinco maiores contribuidores o excesso deixa de ser positivo.
- CAGR 17,87% contra QQQ 19,56%.
- Sharpe 0,70 contra 0,79 dos pesos iguais.
- Queda máxima -48,3% contra -33,7% do SPY.
- Alfa FF5+momentum -1,0%/ano, t -0,2 (não significativo).

Leitura: Excesso positivo e percentil alto em U_PIT, mas nulo ou negativo nos nomes não usados, ou seja, vem dos nomes já estudados. Precisa de uma formulação nova e de dados futuros.

### S07: Rentabilidade, 5 nomes, trimestral

**Veredito: reproduzida; inconclusiva na versão corrigida. Decisão: abandonar.**

A favor:

- Réplica do original: reproduzida (CAGR 16,57% contra 16,57% reportado).
- U_PIT 2013-2025: +1,3 pp/ano contra os pesos iguais (EW-Q); intervalo de 95% +1,3 [-4,7; 7,9] (inclui zero).
- Subperíodos acima dos pesos iguais: 2 de 3.

Contra:

- Com custo de 0,25%: +1,1 pp (limiar de relevância económica: 2 pp).
- Nomes nunca usados em testes fundamentais (U_UNSEEN): -3,4 pp.
- Percentil 0,78 contra 1000 carteiras aleatórias comparáveis (a regra de suporte exige 0,95).
- Sem os cinco maiores contribuidores o excesso deixa de ser positivo.
- CAGR 14,24% contra SPY 14,56%.
- CAGR 14,24% contra QQQ 19,56%.
- Sharpe 0,73 contra 0,79 dos pesos iguais.
- Queda máxima -34,8% contra -33,7% do SPY.
- Alfa FF5+momentum +0,1%/ano, t 0,0 (não significativo).

Leitura: Mecanismo económico plausível e pouca rotação, mas o excesso fica abaixo do limiar económico e é negativo nos nomes não usados. A ideia de rentabilidade pode voltar numa hipótese nova, não nesta regra.

### S08: CashQuality, 5 nomes, trimestral

**Veredito: reproduzida; inconclusiva na versão corrigida. Decisão: melhorar.**

A favor:

- Réplica do original: reproduzida (CAGR 17,25% contra 17,25% reportado).
- U_PIT 2013-2025: +5,0 pp/ano contra os pesos iguais (EW-Q); intervalo de 95% +5,0 [-7,3; 19,3] (inclui zero).
- Com custo de 0,25%: +4,7 pp (limiar de relevância económica: 2 pp).
- Percentil 0,97 contra 1000 carteiras aleatórias comparáveis (a regra de suporte exige 0,95).
- Subperíodos acima dos pesos iguais: 3 de 3.
- CAGR 17,95% contra SPY 14,56%.

Contra:

- Nomes nunca usados em testes fundamentais (U_UNSEEN): -0,6 pp.
- Sem os cinco maiores contribuidores o excesso deixa de ser positivo.
- CAGR 17,95% contra QQQ 19,56%.
- Sharpe 0,71 contra 0,79 dos pesos iguais.
- Queda máxima -51,6% contra -33,7% do SPY.
- Alfa FF5+momentum +8,6%/ano, t 1,5 (não significativo).

Leitura: Excesso positivo em U_PIT e nos três subperíodos, mas negativo nos nomes não usados e muito sensível à regra de dados do CFO e à remoção dos maiores contribuidores.

### S09: QARP4, 10 nomes, trimestral

**Veredito: refutada na versão corrigida. Decisão: abandonar.**

A favor:

- Queda máxima -31,8% contra -33,7% do SPY.

Contra:

- Réplica do original: não reproduzida (CAGR 15,20% contra 16,21% reportado).
- U_PIT 2013-2025: -1,0 pp/ano contra os pesos iguais (S09-EW); intervalo de 95% -1,0 [-7,6; 5,6] (inclui zero).
- Com custo de 0,25%: -1,4 pp (limiar de relevância económica: 2 pp).
- Nomes nunca usados em testes fundamentais (U_UNSEEN): -0,2 pp.
- Percentil 0,50 contra 1000 carteiras aleatórias comparáveis (a regra de suporte exige 0,95).
- Subperíodos acima dos pesos iguais: 1 de 3.
- Sem os cinco maiores contribuidores o excesso deixa de ser positivo.
- CAGR 11,65% contra SPY 14,56%.
- CAGR 11,65% contra QQQ 19,56%.
- Sharpe 0,62 contra 0,79 dos pesos iguais.
- Alfa FF5+momentum -1,6%/ano, t -0,5 (não significativo).

Leitura: A réplica falha o limite de reprodução parcial por pouco e, no universo completo, não supera os pesos iguais. Tem a menor queda do conjunto, o que é uma propriedade de risco, não de retorno.

### S10: EqualFactors, 5 nomes, trimestral

**Veredito: refutada na versão corrigida. Decisão: abandonar.**

A favor:

- Réplica do original: reproduzida (CAGR 17,35% contra 17,35% reportado).

Contra:

- U_PIT 2013-2025: -8,9 pp/ano contra os pesos iguais (EW-Q); intervalo de 95% -8,9 [-18,7; 1,8] (inclui zero).
- Com custo de 0,25%: -9,2 pp (limiar de relevância económica: 2 pp).
- Nomes nunca usados em testes fundamentais (U_UNSEEN): -7,5 pp.
- Percentil 0,02 contra 1000 carteiras aleatórias comparáveis (a regra de suporte exige 0,95).
- Subperíodos acima dos pesos iguais: 0 de 3.
- Sem os cinco maiores contribuidores o excesso deixa de ser positivo.
- CAGR 4,07% contra SPY 14,56%.
- CAGR 4,07% contra QQQ 19,56%.
- Sharpe 0,28 contra 0,79 dos pesos iguais.
- Queda máxima -50,5% contra -33,7% do SPY.
- Alfa FF5+momentum -12,9%/ano, t -3,7.

Leitura: O pior resultado no universo completo, com alfa negativo. O bom resultado original não sobrevive.

### S11: E4: seis calendários da S01

**Veredito: refutada na versão corrigida. Decisão: abandonar.**

A favor:

- Réplica do original: reproduzida (CAGR 17,31% contra 17,31% reportado).

Contra:

- U_PIT 2013-2025: -4,9 pp/ano contra os pesos iguais (EW-E4); intervalo de 95% -4,9 [-13,4; 4,2] (inclui zero).
- Com custo de 0,25%: -5,3 pp (limiar de relevância económica: 2 pp).
- Nomes nunca usados em testes fundamentais (U_UNSEEN): -4,8 pp.
- Percentil 0,00 contra 1000 carteiras aleatórias comparáveis (a regra de suporte exige 0,95).
- Subperíodos acima dos pesos iguais: 0 de 3.
- Sem os cinco maiores contribuidores o excesso deixa de ser positivo.
- CAGR 7,79% contra SPY 14,56%.
- CAGR 7,79% contra QQQ 19,56%.
- Sharpe 0,43 contra 0,79 dos pesos iguais.
- Queda máxima -50,2% contra -33,7% do SPY.
- Alfa FF5+momentum -7,1%/ano, t -1,8 (não significativo).

Leitura: Repartir por calendários mostra que o valor de janeiro/julho era favorável; a média fica abaixo dos pesos iguais no universo completo.

## 12. Manter, melhorar, abandonar

A decisão é uma regra simples **definida nesta fase, já conhecidos os resultados** (não faz parte do
protocolo congelado): abandonar se refutada ou se o excesso a 0,25% de custo não chega a
2 pp por ano; manter em observação se, além disso, o percentil aleatório for pelo menos 95 e o excesso em
U_UNSEEN for positivo; melhorar nos restantes casos.

- **Manter (só observação, sem dinheiro):** S02.
- **Melhorar (nova formulação, novo congelamento, dados futuros):** S06, S08.
- **Abandonar:** S01, S03, S04, S05, S07, S09, S10, S11. "Abandonar" significa deixar de investir trabalho nesta formulação, não
  que esteja provado que não há efeito.

A ficha para uma eventual observação futura está em
`results/independent-audit/frozen/prospective-v1.json`.

## 13. Hipóteses novas (NÃO TESTADAS)

Nenhuma foi testada. Várias nascem de observar estes mesmos dados, pelo que só dados futuros as podem testar;
testá-las no historial atual não seria evidência independente.

| ID | Hipótese (não testada) | Racional económico | Como testar |
|---|---|---|---|
| H1 | Os mesmos sinais com 20 a 30 posições têm um excesso mais estável do que com 5 | Menos risco específico de uma empresa; o sinal é fraco por ação | Congelar antes; observar a partir de 2027 |
| H2 | Pontuar dentro de cada setor, com métricas próprias para bancos e seguradoras | As rubricas não são comparáveis entre setores; hoje essas empresas ficam fora | Definir fórmulas e cobertura antes de ver retornos |
| H3 | Rentabilidade combinada com momentum, neutra por setor | Dois mecanismos distintos e documentados | Universo congelado; avaliação futura |
| H4 | Crescimento do CFO sobre o CFO total, com janela contabilística menos exigente | Menos exclusões por etiquetas e falta de trimestres | Comparar primeiro a cobertura, sem olhar a retornos |
| H5 | Qualidade e valor (tipo QARP) com limites de setor | Pagar menos por empresas melhores | Pré-registo; observação futura |
| H6 | Repartir o capital por vários calendários, com mais nomes | Retira o acaso da data de rebalanceamento | Observação futura; não escolher o calendário depois |

Ficam por considerar, do dossiê, hipóteses que exigem dados que não temos (por exemplo surpresas de
resultados face ao consenso da época).

## 14. Arquitetura recomendada para o Fin Lab (apenas recomendação)

Não se implementa, não se integra e não se faz paper trading nesta auditoria. O estado atual do Fin Lab não
foi inspecionado. A partir da secção VI do dossiê, com o que a auditoria ensinou:

1. **Dados**: ficheiros em bruto imutáveis com checksum; registo mestre de títulos com CIK por data e ligação
   de sucessores; composição do índice por data; cobertura publicada nome a nome.
2. **Contrato point-in-time**: cada facto tem a data em que ficou disponível; o motor não consegue ler nada
   posterior ao corte.
3. **Dois motores separados**: o de paridade, congelado, e o corrigido; versões de regras imutáveis.
4. **Cada execução** guarda um manifesto (commit, hash do protocolo, hashes dos dados, sementes, artefactos);
   qualquer número mostrado traz o run_id, o universo, a janela e o custo.
5. **Cálculo em Python e DuckDB num worker isolado**, com fila de trabalhos; API só de investigação e de
   leitura; **sem endpoints de ordens**.
6. **IA** apenas para propor hipóteses e auditar; nunca altera dados, resultados nem o holdout.
7. **Antes de qualquer serviço alojado**: rever as licenças das fontes (os dados não podem ser
   redistribuídos) e pôr os testes Python em CI.
8. **Paper trading só se** uma regra congelada passar um teste prospetivo, com decisão humana explícita.

## 15. Pontuações de 0 a 100

**Não são probabilidades de sucesso, nem uma recomendação.** São a rubrica congelada no protocolo, aplicada
por código (`validation/final_report.py`); os valores e todas as entradas estão em
`results/independent-audit/summary.json`.

| Pontuação | Critério |
|---|---|
| Qualidade metodológica | 100 menos 25 por P0, 10 por P1 e 3 por P2 não resolvidos no desenho original (mínimo 0) |
| Robustez | 40% pela fração de cenários (custo, posições, frequência, calendário) acima dos pesos iguais; 30% pelo percentil aleatório; 15% pela fração de subperíodos positivos; 15 pontos se o excesso se mantiver sem os 5 maiores contribuidores |
| Reprodutibilidade | 70% do estado (reproduzida 100, parcial 70, não 30, inconclusiva 10) e 30% da cobertura em % |
| Risco (maior = melhor) | 100 menos até 40 pela queda máxima (limite 60%), até 30 pelo peso máximo médio (limite 40%) e até 30 pelo pior período de 12 meses contra o SPY (limite 30 pp) |
| Potencial de investigação | 40% do estado corrigido (suportada 100, inconclusiva 50, refutada 10), 30% do racional económico e 30% da robustez |

| Estratégia | Qualidade metodológica | Robustez | Reprodutibilidade | Risco (maior = melhor) | Potencial de investigação |
|---|---|---|---|---|---|
| S01 | 0 | 26 | 100 | 18 | 24 |
| S02 | 0 | 89 | 100 | 23 | 63 |
| S03 | 0 | 21 | 100 | 16 | 22 |
| S04 | 0 | 44 | 100 | 32 | 47 |
| S05 | 0 | 12 | 100 | 18 | 21 |
| S06 | 0 | 82 | 100 | 21 | 61 |
| S07 | 0 | 57 | 100 | 30 | 58 |
| S08 | 0 | 76 | 100 | 19 | 61 |
| S09 | 0 | 22 | 51 | 46 | 32 |
| S10 | 0 | 2 | 100 | 20 | 20 |
| S11 | 0 | 4 | 100 | 21 | 17 |

Escolhas que o protocolo não fixava e que foram feitas **nesta fase, já conhecidos os resultados**:

- Qualidade metodológica: contam os problemas do desenho original (F01, F02, F03, F04, F05, F06, F18, F19,
  F20, F21, F22, F27; a F05 não se aplica à S09). Problemas do código deste repositório não contam, nem a F17
  (apenas suspeita). A F02 conta para todas porque todas saíram da mesma busca. **A rubrica satura**: o valor
  antes do limite é negativo em todas, por isso o resultado é 0 para todas e não as distingue.
- Robustez, risco e potencial usam U_PIT, 2013-2025. A robustez muda muito com o universo (abaixo).
- "Pior período de 12 meses": janela de 252 sessões, rendimento da regra menos o do SPY.
- "Sem os 5 maiores": o excesso tem de ser positivo nas duas variantes (percentis originais e recalculados).
- Cobertura: a de U_PIT em 2013-2025.
- **O racional económico é um juízo do auditor, não um dado.** Cada 10 pontos mudam o potencial em 3.

| Estratégia | Metodologia antes do limite 0 | Cenários acima de pesos iguais | Percentil aleatório | Subperíodos positivos | Positivo sem os 5 maiores | Queda máx. % | Peso máx. médio % | Pior 12 meses vs SPY pp | Racional (juízo) |
|---|---|---|---|---|---|---|---|---|---|
| S01 | -15 | 20% de 20 | 0,43 | 1/3 | não | -51,9 | 23,5 | -45,2 | 40 |
| S02 | -15 | 85% de 20 | 0,99 | 2/3 | sim | -44,2 | 23,5 | -36,5 | 55 |
| S03 | -15 | 20% de 20 | 0,26 | 1/3 | não | -56,2 | 22,5 | -52,3 | 40 |
| S04 | -15 | 43% de 21 | 0,73 | 1/3 | não | -40,6 | 14,9 | -35,7 | 45 |
| S05 | -15 | 15% de 20 | 0,20 | 0/3 | não | -53,3 | 22,1 | -32,1 | 45 |
| S06 | -15 | 95% de 20 | 0,97 | 3/3 | não | -48,3 | 22,5 | -37,1 | 55 |
| S07 | -15 | 60% de 20 | 0,78 | 2/3 | não | -34,8 | 21,8 | -34,5 | 70 |
| S08 | -15 | 80% de 20 | 0,97 | 3/3 | não | -51,6 | 22,7 | -39,9 | 60 |
| S09 | -5 | 5% de 20 | 0,50 | 1/3 | não | -31,8 | 11,4 | -24,4 | 70 |
| S10 | -15 | 5% de 20 | 0,02 | 0/3 | não | -50,5 | 22,1 | -47,1 | 50 |
| S11 | -15 | 10% de 10 | 0,00 | 0/3 | não | -50,2 | 21,1 | -39,8 | 40 |

| Estratégia | Racional 0-100 | Justificação |
|---|---|---|
| S01 | 40 | crescimento do CFO: sinal de crescimento, suporte económico fraco a moderado |
| S02 | 55 | crescimento do CFO combinado com momentum de 12 meses, que tem literatura ampla |
| S03 | 40 | o mesmo sinal da S01, com mais rotação |
| S04 | 45 | mistura de sinais correlacionados; a diversificação não acrescenta um mecanismo |
| S05 | 45 | votação entre rankings correlacionados, sem mecanismo próprio |
| S06 | 55 | o mesmo sinal da S02, sem limite setorial |
| S07 | 70 | rentabilidade: mecanismo económico bem estabelecido |
| S08 | 60 | qualidade dos lucros (accruals): mecanismo documentado |
| S09 | 70 | qualidade e valor em conjunto: mecanismo económico bem estabelecido |
| S10 | 50 | média de fatores heterogéneos, sem justificação para os pesos iguais |
| S11 | 40 | o mesmo sinal da S01 repartido por calendários: reduz o acaso da data, não cria sinal |

Sensibilidade da robustez ao universo:

| Estratégia | Robustez em U_PIT (usada) | em U34 corrigido | em U_UNSEEN |
|---|---|---|---|
| S01 | 26 | 87 | 20 |
| S02 | 89 | 77 | 82 |
| S03 | 21 | 88 | 22 |
| S04 | 44 | 70 | 7 |
| S05 | 12 | 74 | 20 |
| S06 | 82 | 74 | 48 |
| S07 | 57 | 29 | 16 |
| S08 | 76 | 82 | 28 |
| S09 | 22 | 68 | 34 |
| S10 | 2 | 43 | 7 |
| S11 | 4 | 71 | 0 |

## 16. O que não foi possível confirmar

- Os dados originais perderam-se; tudo é reconstrução. A lista original das 150 empresas não foi guardada.
- A S09: parte da diferença é provavelmente o filtro da amostra (inferência); o resto fica por explicar.
- Os preços não foram verificados contra uma segunda fonte independente (salvo a comparação Yahoo e
  sp500-data nas 34); não há retornos de delisting do tipo CRSP; os movimentos extremos citados não foram
  confirmados localmente.
- Qual das fontes está certa nos dias de cisão (F17).
- Datas de anúncio das entradas e saídas do índice; identidade de algumas etiquetas; predecessores que falham
  o teste contabilístico ficam sem ligação.
- A sessão de 2026-12-10 não está incluída.
- Impostos, câmbio, spreads, liquidez e impacto de mercado.
- Qualquer capacidade preditiva futura: não existe período limpo.
- Esta auditoria foi feita por agentes de IA e não teve revisão humana independente.

## 17. Definição de concluído, ponto a ponto

| Pedido | Estado |
|---|---|
| Auditar repositório, documentos, estratégias, código e testes (P0-P3) | Cumprido |
| Reconstruir dados com acesso autorizado à SEC e disponibilidade point-in-time, incluindo reexpressões | Cumprido, com as limitações da secção 16 |
| Preços até à última sessão completa | **Parcial**: até 2026-12-09; falta a sessão de 2026-12-10 |
| Documentar fontes, cobertura, versões e checksums; não inventar nem redistribuir dados | Cumprido; os números só se verificam por completo com os dados locais |
| Replicar S01-S11 e controlos com o motor original | **Parcial**: S09 não reproduzida; o motor não é uma implementação de raiz |
| Avaliação corrigida: 2013-2025, 2026 reiniciado e contínuo, 2013 à última sessão, ranking atual, universo alargado | Cumprido; sem período nunca visto |
| Robustez: custos, posições, frequência e calendário, regimes, exclusões, 1000 aleatórias, bootstrap, walk-forward, testes múltiplos | Cumprido; sem carteiras aleatórias em U_SEEN nem em U150 (exceto S09) |
| Relatório final com vereditos e pontuações | Cumprido |
| Alterações em PRs pequenos e auditáveis | **Não cumprido como pedido**: o utilizador autorizou commits diretos em `develop`; não houve revisão por PR |
| Testes protegidos em CI | **Não cumprido** (F16) |
| Sem ordens, credenciais, dados pessoais ou implementação no Fin Lab | Cumprido |

## 18. Rastreabilidade

Os números das tabelas e dos textos de resultados são lidos dos ficheiros abaixo. As execuções têm `run_id` e
o sha256 do `run.json` local; os agregados de cobertura são identificados pelo sha256 do próprio ficheiro.
`python -m validation.final_report --check` e `tests/test_final_report.py` falham se o relatório deixar de
coincidir com eles. Documentos de cada fase: [LEGACY_REPLICATION.md](LEGACY_REPLICATION.md),
[ATTRIBUTION.md](ATTRIBUTION.md), [CORRECTED_RESULTS.md](CORRECTED_RESULTS.md),
[ROBUSTNESS.md](ROBUSTNESS.md), [INFERENCE.md](INFERENCE.md), [DATA_COVERAGE.md](DATA_COVERAGE.md).

| Ficheiro (em results/independent-audit/) | sha256 | run_id | run.json sha256 |
|---|---|---|---|
| legacy/core34-v2.json | be1cbd08c05f71da47ca4983abfe74125649195c5a808ba9c9ef2a03de08b57b | legacy-core34-v2 | c8d88b26435a64b8b5d41680222e01cbce6c50b33f761c84cfb772a6cee52db5 |
| legacy/s09.json | 1b2e0e7bd82ef71277347cb31e60c76424014fad3d95fe2ac281ca7595b6a9f6 | legacy-s09 | 0cde9157d19b33c0ed6d96db02ccc473f1194568d6a44380be1b99aa3bf2b232 |
| attribution/ladder-v3-d3.json | 38a82f414d0f0a1270a7101597fd26376d9e63ed045ebe9efa2e047fa49fb4d4 | attribution-v3-d3 | 76c8564deb6d4a741460c20bee49661ebda3ea69bb9699cb7a4575c5e9248d6f |
| corrected/results.json | a7462d67b629ebe06a678acd99e20b59469f281abaed964910f82b9580830551 | corrected-v3 | efe306c8ef5d9bae9a5412ccce0f60a1e236073ef963bed697f8d087e0b89482 |
| corrected/latest-2026-12-09.json | 648bdb29edb3fbf46e0b0cc055407766e6843683bd41ac6e50260381b0fb7dd0 | corrected-v3 | efe306c8ef5d9bae9a5412ccce0f60a1e236073ef963bed697f8d087e0b89482 |
| corrected/n_sensitivity.json | df108c3c455c65f4e7efdbe16f834c2a2d6d76597d4725ac9980abc3bf7de2ba | corrected-v3 | efe306c8ef5d9bae9a5412ccce0f60a1e236073ef963bed697f8d087e0b89482 |
| corrected/rolling_12m.json | 20504c3786c81529317fd78c526e422ac99d257669ac0da084a48b00f40a4e39 | corrected-v3 | efe306c8ef5d9bae9a5412ccce0f60a1e236073ef963bed697f8d087e0b89482 |
| robustness/summary.json | e1830fdaea8a9f3effeedc6b2e3113fc5a18cd4b973778ee3790168d8dd36ba4 | robustness-v3 | 837f850871467db6320dab89f63c35eadb156c15f1bd6ae4f12b1d9ec973d102 |
| robustness/bootstrap.json | 5461f591bbae806b15c165851a83d6524d8ab2dd45c239f3f712035e247edb70 | robustness-v3 | 837f850871467db6320dab89f63c35eadb156c15f1bd6ae4f12b1d9ec973d102 |
| robustness/exclusion.json | cc5f078f955f6e821f83d81894fb79fd3b3ad000b3010e3bc58460beb7a53f3a | robustness-v3 | 837f850871467db6320dab89f63c35eadb156c15f1bd6ae4f12b1d9ec973d102 |
| inference/multiplicity.json | 359e4ab1645350806880113d25cb092f36cc21099e81083e5afd7f46837379b0 | inference-v3 | 1f35ad72e18abb262cc2e511ccc00d784514771b982d13b03d31d70d77c14438 |
| inference/search_space.json | 26f6bfbdb91bc7db24405a2e084596807864618206f3975ba1bf38c1c8f91640 | inference-v3 | 1f35ad72e18abb262cc2e511ccc00d784514771b982d13b03d31d70d77c14438 |
| inference/walk_forward.json | b4a6c84dedde94b797004a1e11bf7acd31fdb27d79500136773e92be8f65c16b | inference-v3 | 1f35ad72e18abb262cc2e511ccc00d784514771b982d13b03d31d70d77c14438 |
| inference/ranking.json | 3e27150a334b72c7cfe98c9974000025d371fcc86ed619f7062ba318127f9558 | inference-v3 | 1f35ad72e18abb262cc2e511ccc00d784514771b982d13b03d31d70d77c14438 |
| inference/regressions.json | a27927081c3192abd5438f6b2e02e62262cb5332bad217a70c8b97359db63c27 | inference-v3 | 1f35ad72e18abb262cc2e511ccc00d784514771b982d13b03d31d70d77c14438 |
| inference/deflated_sharpe.json | f7165029816229980f82519e7226dad4461fe595723dbcc074a29a1f725ee074 | inference-v3 | 1f35ad72e18abb262cc2e511ccc00d784514771b982d13b03d31d70d77c14438 |
| inference/parity_po.json | 7348caba3f14385934abb4e0034ed676c699550cf4114ff1507f7ac509b38d58 | inference-v3 | 1f35ad72e18abb262cc2e511ccc00d784514771b982d13b03d31d70d77c14438 |
| coverage/dataset-v3/pit_coverage_summary.json | 53308495f267e5fd16d15d08e6dd77d5beee637284ce3ab54c1680082a313afa | - | - |
| coverage/dataset-v3/security_master_summary.json | 0a9f1f7f46cbac3dd2f2690b1425afcbbfcdbb942a29f9587af53e656c9a7cc3 | - | - |
| coverage/restatements.json | 57b0a7024d83c5a006fb0b23fc3e7330061eae9a09105779db833b368ec12d04 | - | - |
| coverage/survivorship.json | 652930a58332682b8b0b49eef58b98a187716a565e1175c776388615ada4a29d | - | - |
